import pandas as pd
import numpy as np

def compute_right_heatmap(x_bin, y_bin, csv_path='combined.csv', nx=10, ny=18, field_width=200, field_height=450):
    df = pd.read_csv(csv_path).dropna(subset=['x1','y1'])
    df[['x1','y1','x2','y2']] -= 5
    dx = field_width / nx
    dy = field_height / ny

    df['x_bin'] = (df['x1'] // dx).astype(int).clip(0, nx-1)
    df['y_bin'] = (df['y1'] // dy).astype(int).clip(0, ny-1)
    df['x2_bin'] = (df['x2'] // dx).astype(int).clip(0, nx-1)
    df['y2_bin'] = (df['y2'] // dy).astype(int).clip(0, ny-1)

    # 筛选起点格子
    df_sel = df[(df['x_bin']==x_bin) & (df['y_bin']==y_bin)]

    # 聚合每个落点格子：总传盘数 & 成功次数
    completion_grid = df_sel.groupby(['x2_bin','y2_bin']).agg(
        total_passes=('pass_type', 'count'),
        success_passes=('pass_type', lambda x: x.isin(['Pass','Score']).sum())
    ).reset_index()

    # 每个格子成功率 = 成功次数 / 落在该格子的总传盘数
    completion_grid['completion_prob'] = completion_grid['success_passes'] / completion_grid['total_passes']

    # 初始化矩阵
    heatmap_matrix = [[None for _ in range(nx)] for _ in range(ny)]
    for _, row in completion_grid.iterrows():
        x2b, y2b, prob = int(row['x2_bin']), int(row['y2_bin']), float(row['completion_prob'])
        heatmap_matrix[y2b][x2b] = prob

    return heatmap_matrix
