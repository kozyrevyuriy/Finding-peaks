import os
import glob
import pandas as pd
import numpy as np
import re
from scipy.ndimage import uniform_filter1d
from scipy.signal import find_peaks


def detect_unit_multiplier(column_name):
    if 'мкА' in column_name:
        return 1e-6
    elif 'нА' in column_name:
        return 1e-9
    

def find_header_line(lines):
    for i, line in enumerate(lines):
        if ('Время' in line) and ('Потенциал' in line) and ('Ток'in line):
            columns = re.split(r'\s{2,}', line)
            return i, columns


def process_file(file_path, prom_max, height_max, prom_min, height_min):
    print(f"\nОбрабатываю файл: {os.path.basename(file_path)}")
    with open(file_path, 'r', encoding='windows-1251') as f:
        lines = f.readlines()
    header_line_index, columns = find_header_line(lines)
    df = pd.read_csv(
        file_path,
        skiprows=header_line_index + 1,
        sep=r'\s+',
        names=columns,
        header=None,
        engine='python',
        encoding='windows-1251',
        decimal='.'
    )
    for c in df.columns:
        if 'Потенциал' in c:
            pot_col = c
        if 'Ток' in c:
            cur_col = c
    
    df[pot_col] /= 1000.0
    df[cur_col] *= detect_unit_multiplier(cur_col)

    d_current = np.gradient(df[cur_col].values)
    std_derivative = np.std(d_current)
    apply_smoothing = std_derivative > 1e-6
    if apply_smoothing:
        w = max(3, int(std_derivative/1e-6)*2+1)
        smoothed = uniform_filter1d(df[cur_col].values, size=w)
        print(f"Сглаживание, окно={w}")
    else:
        smoothed = df[cur_col].values
        print("Сглаживание не требуется")


    peaks_max, _ = find_peaks(smoothed, prominence=prom_max/1000000, height=height_max/1000000)
    peaks_min, _ = find_peaks(-smoothed, prominence=prom_min/1000000, height=height_min/1000000)
    print(f"Найдено максимумов: {len(peaks_max)}, минимумов: {len(peaks_min)}")

    results = []

    row = {'Filename': os.path.basename(file_path)}

    for i, i_max in enumerate(peaks_max, start=1):
        row[f'Ea{i}, V'] = df.loc[i_max, pot_col]
        row[f'Ia{i}, A'] = df.loc[i_max, cur_col]

    for i, i_min in enumerate(peaks_min, start=1):
        row[f'Ec{i}, V'] = df.loc[i_min, pot_col]
        row[f'Ic{i}, A'] = df.loc[i_min, cur_col]

    results.append(row)
    return results


def main():
    prom_max = float(input("Введите выраженность пика для максимумов в mkA: "))
    height_max = float(input("Введите минимальную высоту для максимумов в mkA: "))
    prom_min = float(input("Введите выраженность пика для минимумов в mkA: "))
    height_min = float(input("Введите минимальную высоту для минимумов в mkA: "))
    
    folder = input("Путь к папке с *.txt (Enter=текущая): ").strip() or os.getcwd()
    if not os.path.exists(folder):
        print(f"Папка не найдена: {folder}")
        return
    print(f"Ищу *.txt в {folder}")

    all_results = []
    for fp in glob.glob(os.path.join(folder, '*.txt')):
        try:
            all_results += process_file(fp, prom_max, height_max, prom_min, height_min)
        except Exception as e:
            print(f"Ошибка {fp}: {e}")

    df_out = pd.DataFrame(all_results)

    cols = ['Filename']

    number_max_ea = sum(col.startswith('Ea') for col in df_out.columns)
    number_max_ec = sum(col.startswith('Ec') for col in df_out.columns)
    
    for i in range(1, number_max_ea + 1):
        cols += [f'Ea{i}, V', f'Ia{i}, A']
    for i in range(1, number_max_ec + 1):
        cols += [f'Ec{i}, V', f'Ic{i}, A']

    df_out = df_out.reindex(columns=cols)
    df_out.to_excel('output.xlsx', index=False)
    print("Сохранено output.xlsx")


if __name__ == '__main__':
    main()
    input("Enter для выхода...")