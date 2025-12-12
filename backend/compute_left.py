import pandas as pd
import numpy as np

def compute_left_heatmap(csv_path='combined.csv', nx=10, ny=18, field_width=200, field_height=450):
    df = pd.read_csv(csv_path).dropna(subset=['x1','y1'])
    df[['x1','y1','x2','y2']] -= 5
    dx = field_width / nx
    dy = field_height / ny

    df['x_bin'] = (df['x1'] // dx).astype(int).clip(0, nx-1)
    df['y_bin'] = (df['y1'] // dy).astype(int).clip(0, ny-1)

    grid_stats = df.groupby(['x_bin','y_bin']).agg(
        total_passes=('pass_id','count'),
        score_passes=('pass_type', lambda x: ((x=='Score') ).sum())
    ).reset_index()
    grid_stats['score_prob'] = grid_stats['score_passes'] / grid_stats['total_passes']

    heatmap_matrix = np.full((ny, nx), np.nan)
    for _, row in grid_stats.iterrows():
        heatmap_matrix[int(row['y_bin']), int(row['x_bin'])] = row['score_prob']

    # NaN 转 None，保证 JSON 可解析
    heatmap_matrix = np.where(np.isnan(heatmap_matrix), None, heatmap_matrix)
    return heatmap_matrix.tolist()
