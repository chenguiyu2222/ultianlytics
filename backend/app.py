from flask import Flask, jsonify, request
from flask_cors import CORS
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")  # 非交互式后端
import matplotlib.pyplot as plt
import seaborn as sns
import io, base64
from flask import Flask, request, jsonify
import pandas as pd
import os

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}}, supports_credentials=True)

CSV_PATH = 'combined_new.csv'
NX, NY = 10, 18
FIELD_WIDTH, FIELD_HEIGHT = 200, 450

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
uploaded_df = None

# --- 左图：得分率 ---
@app.route('/api/left_heatmap')
def left_heatmap():
    df = pd.read_csv(CSV_PATH).dropna(subset=['x1','y1'])
    df[['x1','y1','x2','y2']] -= 5
    dx = FIELD_WIDTH / NX
    dy = FIELD_HEIGHT / NY

    df['x_bin'] = (df['x1'] // dx).astype(int).clip(0, NX-1)
    df['y_bin'] = (df['y1'] // dy).astype(int).clip(0, NY-1)

    grid_stats = df.groupby(['x_bin','y_bin']).agg(
        total_passes=('pass_type','count'),
        score_passes=('scored', lambda x: (x==1).sum())
    ).reset_index()

    grid_stats['score_prob'] = grid_stats['score_passes'] / grid_stats['total_passes']

    heatmap_matrix = [[None for _ in range(NX)] for _ in range(NY)]
    for _, row in grid_stats.iterrows():
        heatmap_matrix[int(row['y_bin'])][int(row['x_bin'])] = float(row['score_prob'])

    return jsonify({'matrix': heatmap_matrix})

# --- 右图：成功率 ---
@app.route('/api/right_heatmap')
def right_heatmap():
    x_bin = int(request.args.get('x_bin'))
    y_bin = int(request.args.get('y_bin'))

    df = pd.read_csv(CSV_PATH).dropna(subset=['x1','y1'])
    df[['x1','y1','x2','y2']] -= 5
    dx = FIELD_WIDTH / NX
    dy = FIELD_HEIGHT / NY

    df['x_bin'] = (df['x1'] // dx).astype(int).clip(0, NX-1)
    df['y_bin'] = (df['y1'] // dy).astype(int).clip(0, NY-1)
    df['x2_bin'] = (df['x2'] // dx).astype(int).clip(0, NX-1)
    df['y2_bin'] = (df['y2'] // dy).astype(int).clip(0, NY-1)

    df_sel = df[(df['x_bin']==x_bin) & (df['y_bin']==y_bin)]
    df_sel['completed'] = df_sel['pass_type'].isin(['Pass','Score']).astype(int)

    completion_grid = df_sel.groupby(['x2_bin','y2_bin']).agg(
        total_passes=('completed','count'),
        success_passes=('completed','sum')
    ).reset_index()

    completion_grid['completion_prob'] = completion_grid['success_passes'] / completion_grid['total_passes']

    heatmap_matrix = [[None for _ in range(NX)] for _ in range(NY)]
    for _, row in completion_grid.iterrows():
        heatmap_matrix[int(row['y2_bin'])][int(row['x2_bin'])] = float(row['completion_prob'])

    return jsonify({'matrix': heatmap_matrix})

# --- 右图：落点传盘次数 ---
@app.route('/api/right_count_heatmap')
def right_count_heatmap():
    x_bin = int(request.args.get('x_bin'))
    y_bin = int(request.args.get('y_bin'))

    df = pd.read_csv(CSV_PATH).dropna(subset=['x1','y1'])
    df[['x1','y1','x2','y2']] -= 5
    dx = FIELD_WIDTH / NX
    dy = FIELD_HEIGHT / NY

    df['x_bin'] = (df['x1'] // dx).astype(int).clip(0, NX-1)
    df['y_bin'] = (df['y1'] // dy).astype(int).clip(0, NY-1)
    df['x2_bin'] = (df['x2'] // dx).astype(int).clip(0, NX-1)
    df['y2_bin'] = (df['y2'] // dy).astype(int).clip(0, NY-1)

    df_sel = df[(df['x_bin']==x_bin) & (df['y_bin']==y_bin)]
    count_grid = df_sel.groupby(['x2_bin','y2_bin']).size().reset_index(name='count')

    heatmap_matrix = [[None for _ in range(NX)] for _ in range(NY)]
    for _, row in count_grid.iterrows():
        heatmap_matrix[int(row['y2_bin'])][int(row['x2_bin'])] = int(row['count'])

    return jsonify({'matrix': heatmap_matrix})
from flask import jsonify, request
import pandas as pd
import numpy as np

# 假定全局常量：CSV_PATH, NX, NY, FIELD_WIDTH, FIELD_HEIGHT 已在 app.py 中定义

def compute_left_score_prob_possession_level(df):
    """
    尝试以 possession/point 为单位估计每个格子作为起点的最终得分概率。
    返回：score_matrix[ny][nx]（python list of lists），元素为 float (0..1) 或 None
    """
    # 1) 首先查找可能的 possession 列名
    poss_cols = [c for c in ['possession_id', 'pos_id', 'point_id', 'point'] if c in df.columns]
    if len(poss_cols) == 0:
        # 无 possession 信息，退回到粗略近似（以单次 pass 的 Score 事件作为“得分”）
        return None  # 表示无法用 possession-level 计算

    poss_col = poss_cols[0]

    # 2) 我们需要一个能表明“该 possession 最终由进攻方得分”的列或推导方法
    # 检查是否有直接最终结果字段:
    final_cols = [c for c in ['possession_outcome', 'point_outcome', 'is_score', 'outcome'] if c in df.columns]
    if len(final_cols) > 0:
        final_col = final_cols[0]
        # 假设 final_col 为可以判断得分与否的列（例如 'score'/'goal'/'turnover'），需要映射到 0/1
        # 尝试把它按字符串/数值映射为是否得分
        # We'll convert truthy indicators to 1, else 0
        poss_outcomes = df.groupby(poss_col)[final_col].first().apply(lambda v: 1 if str(v).lower() in ('1','true','score','scored','goal','yes') else 0)
    else:
        # 没有直接 possession-level outcome 列 —— 尝试通过 event sequence 判断：
        # 假设 dataframe 中按时间排序，并且包含 pass_type，其中 pass_type=='Score' 表示本方在该 possession 中得分（终结）
        # 我们判断：一个 possession 是否有任一 pass_type == 'Score'，若有则认为该 possession 最终为攻方得分
        poss_outcomes = df.groupby(poss_col)['pass_type'].apply(lambda s: int((s=='Score').any()))

    # 3) 找出每个 possession 的第一个 throw 的格子（即 possession 的起点格子）
    # 假设 DataFrame 中事件按时间排序，groupby.first() 可取第一行
    # 先计算 x_bin,y_bin for origin throws (df already has x_bin,y_bin)
    first_throw = df.sort_values(by=[poss_col]).groupby(poss_col).first().reset_index()
    # Merge possession outcome
    poss_df = first_throw[[poss_col,'x_bin','y_bin']].copy()
    poss_df = poss_df.merge(poss_outcomes.rename('is_score'), left_on=poss_col, right_index=True, how='left')

    # 4) 对 possession 起点格子统计最终得分概率
    agg = poss_df.groupby(['x_bin','y_bin']).agg(
        n_poss=('is_score','count'),
        n_score=('is_score','sum')
    ).reset_index()
    agg['score_prob'] = agg['n_score'] / agg['n_poss']

    # 5) 填回矩阵
    score_matrix = [[None for _ in range(NX)] for _ in range(NY)]
    for _, r in agg.iterrows():
        xb = int(r['x_bin']); yb = int(r['y_bin'])
        score_matrix[yb][xb] = float(r['score_prob'])
    return score_matrix


def compute_left_score_prob_immediate_score(df):
    """
    退回策略：把某格子作为起点时，该起点抛掷中直接为 pass_type=='Score' 的比例视为 score_prob（弱近似）。
    返回 matrix (ny x nx) with floats or None
    """
    agg = df.groupby(['x_bin','y_bin']).agg(
        n_throws=('pass_type','count'),
        n_score=('scored', lambda s: (s==1).sum())
    ).reset_index()
    agg['score_prob'] = agg['n_score'] / agg['n_throws']
    score_matrix = [[None for _ in range(NX)] for _ in range(NY)]
    for _, r in agg.iterrows():
        xb = int(r['x_bin']); yb = int(r['y_bin'])
        score_matrix[yb][xb] = float(r['score_prob'])
    return score_matrix


from flask import jsonify, request
import pandas as pd

@app.route('/api/right_epo_heatmap')
def right_epo_heatmap():
    x_bin = int(request.args.get('x_bin'))
    y_bin = int(request.args.get('y_bin'))

    # --- Load & preprocess ---
    df = pd.read_csv(CSV_PATH).dropna(subset=['x1','y1'])
    df[['x1','y1','x2','y2']] -= 5

    dx = FIELD_WIDTH / NX
    dy = FIELD_HEIGHT / NY

    df['x_bin'] = (df['x1'] // dx).astype(int).clip(0, NX-1)
    df['y_bin'] = (df['y1'] // dy).astype(int).clip(0, NY-1)
    df['x2_bin'] = (df['x2'] // dx).astype(int).clip(0, NX-1)
    df['y2_bin'] = (df['y2'] // dy).astype(int).clip(0, NY-1)

    # ==== Compute left heatmap score_prob ====
    left_agg = df.groupby(['x_bin','y_bin']).agg(
        total_origin=('pass_type','count'),
        score_origin=('scored', lambda s: (s==1).sum())
    ).reset_index()

    left_agg['score_prob'] = left_agg['score_origin'] / left_agg['total_origin']

    score_matrix = [[None for _ in range(NX)] for _ in range(NY)]
    for _, r in left_agg.iterrows():
        xb = int(r['x_bin'])
        yb = int(r['y_bin'])
        score_matrix[yb][xb] = float(r['score_prob'])

    # ==== Select origin cell ====
    df_sel = df[(df['x_bin']==x_bin) & (df['y_bin']==y_bin)].copy()

    epo_matrix = [[None for _ in range(NX)] for _ in range(NY)]
    if df_sel.shape[0] == 0:
        return jsonify({'matrix': epo_matrix})

    # ==== Completion stats per destination ====
    landing_agg = df_sel.groupby(['x2_bin','y2_bin']).agg(
        total=('pass_type','count'),
        succ=('pass_type', lambda s: s.isin(['Pass','Score']).sum())
    ).reset_index()

    # ==== Compute EPO per destination ====
    for _, r in landing_agg.iterrows():
        lx = int(r['x2_bin'])
        ly = int(r['y2_bin'])

        total = int(r['total'])
        succ = int(r['succ'])
        fail = total - succ

        if total == 0:
            continue

        p_comp = succ / total
        p_fail = fail / total

        score_prob_dest = score_matrix[ly][lx]

        # ★ default score_prob(dest) = 1.0 if missing
        if score_prob_dest is None:
            score_prob_dest = 0.8

        # === New EPO formula ===
        epo = p_comp * score_prob_dest + p_fail * 0.7*0.7 - p_fail * 0.7

        epo_matrix[ly][lx] = float(epo)

    return jsonify({'matrix': epo_matrix})

@app.route("/api/team_avg_distance")
def team_avg_distance():
    """
    Return bar plot data for average throw distance per team.
    Need fields: team_name, start_x, start_y, end_x, end_y.
    """
    import numpy as np
    import pandas as pd

    df = pd.read_csv(CSV_PATH).dropna(subset=['x1','y1'])
    df[['x1','y1','x2','y2']] -= 5

    # 计算距离
    df["distance"] = np.sqrt((df["x1"] - df["x2"])**2 + 
                             (df["y1"] - df["y2"])**2)

    # groupby team
    grouped = df.groupby("team_name")["distance"].mean().reset_index().sort_values('distance', ascending=True)

    # 输出 JSON
    return {
        "team": grouped["team_name"].tolist(),
        "avg_distance": grouped["distance"].round(2).tolist()
    }

@app.route('/api/team_list')
def team_list():
    df = pd.read_csv(CSV_PATH).dropna(subset=['x1','y1'])
    df[['x1','y1','x2','y2']] -= 5
    teams = sorted(df["team_name"].unique().tolist())
    return jsonify(teams)
    
# 生成队伍 x1,y1 热力图 PNG
import io, base64
from flask import Flask, request, jsonify, send_file
import matplotlib.pyplot as plt

@app.route("/api/team_heatmap_base64")
def team_heatmap_base64():
    team = request.args.get("team")
    if team is None:
        return jsonify({"error": "Team not specified"}), 400

    # 读取数据并生成热力图
    df = pd.read_csv(CSV_PATH).dropna(subset=['x1','y1'])
    df[['x1','y1']] -= 5
    df_team = df[df['team_name'] == team]

    fig, ax = plt.subplots(figsize=(6, 12))
    ax.set_xlim(0, 200)
    ax.set_ylim(0, 450)

    # KDE 热力图
    import seaborn as sns
    sns.kdeplot(data=df_team, x="x1", y="y1", fill=True, cmap="Reds", ax=ax, bw_adjust=0.6, thresh=0.05, levels=100)

    # 场地边界
    import matplotlib.patches as patches
    ax.add_patch(patches.Rectangle((0,0),200,450,fill=False,edgecolor='black',linewidth=2))
    ax.add_patch(patches.Rectangle((0,0),200,75,fill=False,edgecolor='red',linewidth=3))
    ax.axhline(y=75, color='gray', linestyle='--', linewidth=1)
    ax.axhline(y=375, color='gray', linestyle='--', linewidth=1)
    
    # 输出为 PNG bytes
    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight')
    plt.close(fig)
    buf.seek(0)
    img_base64 = base64.b64encode(buf.read()).decode('utf-8')

    return jsonify({"img_base64": img_base64})

import numpy as np

df = pd.read_csv(CSV_PATH).dropna(subset=['x1','y1'])

# -----------------------------
# 坐标偏移对齐
# -----------------------------
df[["x1", "y1", "x2", "y2"]] -= 5


# -----------------------------
# 传盘分类函数
# -----------------------------
def classify_throw(row):
    dx = row["x2"] - row["x1"]
    dy = row["y2"] - row["y1"]
    distance = np.sqrt(dx*dx + dy*dy)
    angle = np.degrees(np.arctan2(dy, dx))
    if angle == 180:
        angle = -180
    forward = dy <= 0
    backward = dy > 0

    throw_type = "other"

    if backward:
        throw_type = "dump"
    elif distance <= 30 and forward and -120 <= angle <= -60:
        throw_type = "toss"
    elif distance <= 120 and forward:
        if -30 <= angle <= 0:
            throw_type = "backhand swing"
        elif -180 <= angle < -150:
            throw_type = "flick swing"
        elif -90 <= angle < -30:
            throw_type = "backhand"
        elif -150 <= angle < -90:
            throw_type = "flick"
    elif distance > 120 and forward:
        if -150 <= angle <= -30:
            throw_type = "huck"
        else:
            throw_type = "crossfield"

    return pd.Series({"distance": distance, "angle": angle, "throw_type": throw_type})

# 应用到 df
df[["distance", "angle", "throw_type"]] = df.apply(classify_throw, axis=1)


# -----------------------------
# 成功传盘 (Pass or Score)
# -----------------------------
df["is_success"] = df["pass_type"].isin(["Pass", "Score"]).astype(int)

@app.route("/api/overall_throw_stats")
def overall_throw_stats():
    summary = (
        df.groupby("throw_type")
          .agg(
              count=("is_success", "count"),
              success_rate=("is_success", "mean")
          )
          .reset_index()
    )

    return jsonify(summary.to_dict(orient="list"))
@app.route("/api/pass_summary_by_team")
def pass_summary_by_team():
    team = request.args.get("team")
    if team is None:
        return jsonify({"error": "team missing"}), 400

    d = df[df["team_name"] == team]

    if d.empty:
        return jsonify({"error": "team not found"}), 404

    summary = (
        d.groupby("throw_type")
         .agg(
             count=("is_success", "count"),
             success_rate=("is_success", "mean")
         )
         .reset_index()
    )

    return jsonify(summary.to_dict(orient="list"))
@app.route("/api/pass_summary_by_player")
def pass_summary_by_player():
    team = request.args.get("team")
    player = request.args.get("player")

    d = df[(df["team_name"] == team) & (df["player_name"] == player)]

    if d.empty:
        return jsonify({"error": "player not found"}), 404

    summary = (
        d.groupby("throw_type")
         .agg(
             count=("is_success", "count"),
             success_rate=("is_success", "mean")
         )
         .reset_index()
    )

    return jsonify(summary.to_dict(orient="list"))
@app.route("/api/players_by_team")
def players_by_team():

    team = request.args.get("team")
    if team is None:
        return jsonify([])

    players = (
        df[df["team_name"] == team]["player_name"]
        .dropna()
        .unique()
        .tolist()
    )

    return jsonify(sorted(players))
@app.route('/api/team_list')
def api_team_list():
    teams = sorted(df['team'].dropna().unique().tolist())
    return jsonify(teams)
@app.route("/api/pass_network_by_team")
def pass_network_by_team():
    team = request.args.get("team")

    df_team = df[df["team_name"] == team]

    # 节点：每个球员的触盘次数
    node_counts = (
        pd.concat([df_team["thrower"], df_team["receiver"]])
        .value_counts()
        .reset_index()
    )
    node_counts.columns = ["player", "count"]

    nodes = [
        {"id": row["player"], "count": int(row["count"])}
        for _, row in node_counts.iterrows()
    ]

    # 边：传盘次数
    link_counts = (
        df_team.groupby(["thrower", "receiver"]).size().reset_index(name="count")
    )

    links = [
        {
            "source": row["thrower"],
            "target": row["receiver"],
            "count": int(row["count"])
        }
        for _, row in link_counts.iterrows()
    ]

    return {
        "nodes": nodes,
        "links": links
    }

# -------------------------------
# 2️⃣ 主函数：处理上传的 CSV 文件
# -------------------------------
def process_uploaded_file(file_path):
    """
    处理上传的 CSV：
    - 分类传盘
    - 添加 pass_id
    - 构建 possession_id
    - 判断是否得分
    """

    # 读取
    df = pd.read_csv(file_path)

    # 必要字段检查（避免用户乱传文件崩溃）
    required_cols = ["x1", "y1", "x2", "y2", "thrower", "receiver", "pass_type"]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ValueError(f"CSV 缺少必要字段: {missing}")

    df['team_name'] = file_path.split('.')[0]  # 假设文件名格式为 teamname_*.csv
    df['player_name'] = df['thrower']  # 简单假设 player_name 为 thrower
    # -------------------------------
    # 3. 分配 pass_id
    # -------------------------------
    df["pass_id"] = range(len(df))

    # -------------------------------
    # 4. 构建 possession_id（连续传盘）
    # -------------------------------
    possession_ids = [-1] * len(df)
    visited = set()
    pid = 0

    for i in df.index:
        if i in visited:
            continue

        chain = [i]
        visited.add(i)
        end_x = df.loc[i, "x2"]
        end_y = df.loc[i, "y2"]

        # 寻找连续传盘
        while True:
            nxt = df[
                (df["x1"] == end_x) &
                (df["y1"] == end_y) &
                (~df.index.isin(visited))
            ]
            if nxt.empty:
                break

            nxt_idx = nxt.index[0]
            chain.append(nxt_idx)
            visited.add(nxt_idx)

            end_x = df.loc[nxt_idx, "x2"]
            end_y = df.loc[nxt_idx, "y2"]

        # 整个 chain 属于同一个 possession
        for idx in chain:
            possession_ids[idx] = pid

        pid += 1

    df["possession_id"] = possession_ids

    # -------------------------------
    # 5. 判断每个 possession 是否得分
    # -------------------------------
    scoring_events = {"Score"}

    last_event = df.groupby("possession_id")["pass_type"].last()
    possession_score = last_event.isin(scoring_events).astype(int)

    df["scored"] = df["possession_id"].map(possession_score)
    return df
@app.route("/api/upload_csv", methods=["POST"])
def upload_csv():
    global uploaded_df
    file = request.files["file"]
    save_path = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(save_path)

    uploaded_df = process_uploaded_file(save_path)
    #print("Uploaded DF shape:", uploaded_df.shape)

    return jsonify({"message": "CSV uploaded successfully!"})

# -------------------------------

# 2️⃣ 全局传盘统计（无需 team 筛选）
# -------------------------------
@app.route('/api/exploration_pass_summary_global')
def exploration_pass_summary_global():
    global uploaded_df
    #print("Uploaded DF shape:", uploaded_df.shape)

    if uploaded_df is None:
        return jsonify({"error": "No CSV uploaded"}), 400
    # -----------------------------
    # 添加 throw_type
    # -----------------------------
    uploaded_df["throw_type"] = uploaded_df.apply(classify_throw, axis=1)

    # -----------------------------
    # 成功传盘 (Pass or Score)
    # -----------------------------
    uploaded_df["is_success"] = uploaded_df["pass_type"].isin(["pass", "score"]).astype(int)
    summary = uploaded_df.groupby('throw_type').agg(
        count=('pass_id', 'count'),
        success_rate=('is_success', 'mean')
    ).reset_index()
    print(summary)
    return jsonify(summary.to_dict(orient="list"))

# -------------------------------
# 3️⃣ 球员列表
# -------------------------------
@app.route('/api/exploration_players')
def exploration_players():
    global uploaded_df
    #print("Uploaded DF shape:", uploaded_df.shape)

    if uploaded_df is None:
        return jsonify({"error": "No CSV uploaded"}), 400

    if 'player_name' not in uploaded_df.columns:
        return jsonify({"error": "Column 'player_name' not found"}), 400

    players = sorted(uploaded_df['player_name'].dropna().unique().tolist())
    return jsonify(players)


# -------------------------------
# 4️⃣ 球员传盘统计
# -------------------------------
@app.route('/api/exploration_pass_summary_by_player')
def exploration_pass_summary_by_player():
    global uploaded_df
    player = request.args.get("player")
    uploaded_df["is_success"] = uploaded_df["pass_type"].isin(["pass", "score"]).astype(int)

    d = uploaded_df[uploaded_df["player_name"] == player]

    if d.empty:
        return jsonify({"error": "player not found"}), 404

    summary = (
        d.groupby("throw_type")
         .agg(
             count=("is_success", "count"),
             success_rate=("is_success", "mean")
         )
         .reset_index()
    )

    return jsonify(summary.to_dict(orient="list"))


# -------------------------------
# 5️⃣ 传盘热力图（team heatmap）
# -------------------------------
@app.route('/api/exploration_team_heatmap_base641')
def exploration_team_heatmap_base641():
    global uploaded_df

    df_team = uploaded_df.copy()
    print(df_team)

    fig, ax = plt.subplots(figsize=(10, 20),dpi=100)
    ax.set_xlim(0, 200)
    ax.set_ylim(0, 450)

    # KDE 热力图
    import seaborn as sns
    sns.kdeplot(data=df_team, x="x1", y="y1", fill=True, cmap="Reds", ax=ax, bw_adjust=0.6, thresh=0.05, levels=100)

    # 场地边界
    import matplotlib.patches as patches
    ax.add_patch(patches.Rectangle((0,0),200,450,fill=False,edgecolor='black',linewidth=2))
    ax.axhline(y=75, color='gray', linestyle='--', linewidth=1)
    ax.add_patch(patches.Rectangle((0,0),200,75,fill=False,edgecolor='red',linewidth=3))
    ax.axhline(y=375, color='gray', linestyle='--', linewidth=1)
    
    ax.tick_params(axis='both', which='major', labelsize=4)
    # 输出为 PNG bytes
    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight')
    buf.seek(0)
    img_base64 = base64.b64encode(buf.read()).decode('utf-8')
    
    plt.close()
    return jsonify({"img_base64": img_base64})


# -------------------------------
# 6️⃣ 传盘网络
# -------------------------------
@app.route("/api/exploration_pass_network")
def exploration_pass_network():
    global uploaded_df

    if uploaded_df is None:
        return jsonify({"error": "No CSV uploaded"}), 400

    df_team = uploaded_df

    # 节点：触盘次数（thrower + receiver）
    node_counts = (
        pd.concat([df_team["thrower"], df_team["receiver"]])
        .value_counts()
        .reset_index()
    )
    node_counts.columns = ["player", "count"]

    nodes = [
        {"id": row["player"], "count": int(row["count"])}
        for _, row in node_counts.iterrows()
    ]

    # 边：传盘次数
    link_counts = (
        df_team.groupby(["thrower", "receiver"]).size().reset_index(name="count")
    )

    links = [
        {
            "source": row["thrower"],
            "target": row["receiver"],
            "count": int(row["count"])
        }
        for _, row in link_counts.iterrows()
    ]

    return jsonify({
        "nodes": nodes,
        "links": links
    })

import matplotlib.pyplot as plt
import math
import uuid
import os


@app.route("/api/exploration_possession_plots1", methods=["GET"])
def exploration_possession_plots1():
    global uploaded_df

    df = uploaded_df.copy()
    df.fillna('throwaway', inplace=True)
    #print(df)
    # 检查是否存在 possession_id
    if "possession_id" not in df.columns:
        return jsonify({"img_list": []})

    img_list = []

    # 遍历每个回合
    for pid, sub in df.groupby("possession_id"):
        
        fig, ax = plt.subplots(figsize=(3, 6), dpi=100)

        ax.set_xlim(0, 200)
        ax.set_ylim(0, 450)

        # 绘制传球线
        for idx, row in sub.iterrows():
            x1, y1, x2, y2 = row["x1"], row["y1"], row["x2"], row["y2"]
            thrower = row["thrower"]
            receiver = row["receiver"]

            # 最后一传颜色判断
            if idx == sub.index[-1]:
                if str(row.get("pass_type", "")).lower() == "score":
                    color = "green"
                elif str(row.get("pass_type", "")).lower() in ["drop", "throwaway"]:
                    color = "red"
                else:
                    color = "black"
            else:
                color = "black"

            ax.plot([x1, x2], [y1, y2], color=color, linewidth=2)

            # 标注选手名字
            ax.text(x1, y1, thrower, fontsize=8)
            ax.text(x2, y2, receiver, fontsize=8)

        # 场地边界
        import matplotlib.patches as patches
        ax.add_patch(patches.Rectangle((0,0),200,450,fill=False,edgecolor='black',linewidth=2))
        ax.axhline(y=75, color='gray', linestyle='--', linewidth=1)
        ax.add_patch(patches.Rectangle((0,0),200,75,fill=False,edgecolor='red',linewidth=2))
        ax.axhline(y=375, color='gray', linestyle='--', linewidth=1)

        ax.set_title(f"Possession {pid}", fontsize=10)

        buf = io.BytesIO()
        plt.savefig(buf, format="png", bbox_inches="tight")
        
        buf.seek(0)
        img_b64 = base64.b64encode(buf.read()).decode("utf-8")
        img_list.append(img_b64)
        plt.close()

    return jsonify({"img_list": img_list})
import io, base64, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import seaborn as sns
from flask import jsonify

# helper: save fig -> base64 and return length for debug
def fig_to_base64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format='png', bbox_inches='tight')
    buf.seek(0)
    data = buf.read()
    b64 = base64.b64encode(data).decode('utf-8')
    plt.close(fig)
    return b64, len(data)

@app.route('/api/exploration_team_heatmap_base64')
def exploration_team_heatmap_base64():
    global uploaded_df
    if uploaded_df is None:
        return jsonify({"img_base64": "", "error":"no uploaded_df"})

    df_team = uploaded_df.copy()
    # debug prints
    print("exploration_team_heatmap_base64: df_team shape:", df_team.shape)
    print("columns:", df_team.columns.tolist())
    valid = df_team[['x1','y1']].dropna()
    print("valid coords shape:", valid.shape)

    # 如果数据非常少，返回带提示的图片或散点图
    fig, ax = plt.subplots(figsize=(6, 12), dpi=150)
    ax.set_xlim(0, 200)
    ax.set_ylim(0, 450)
    ax.invert_yaxis()

    if valid.shape[0] == 0:
        ax.text(100, 225, "No valid x1,y1 data", ha='center', va='center', fontsize=18, color='red')
    elif valid.shape[0] == 1:
        x = valid['x1'].values[0]; y = valid['y1'].values[0]
        ax.scatter([x], [y], s=100, c='red')
        ax.text(x, y, f"({x},{y})", fontsize=10)
    else:
        try:
            # try KDE but cap parameters to safe values
            sns.kdeplot(data=valid, x="x1", y="y1", fill=True, cmap="Reds",
                        ax=ax, bw_adjust=1.0, thresh=0.01, levels=30)
        except Exception as e:
            print("KDE failed:", e)
            # fallback: scatter with alpha
            ax.scatter(valid['x1'], valid['y1'], s=8, alpha=0.6)
            ax.text(100, 225, "KDE failed, showing points", ha='center', va='center', fontsize=12, color='orange')

    # draw field boundary
    ax.add_patch(patches.Rectangle((0,0),200,450,fill=False,edgecolor='black',linewidth=2))
    ax.axhline(y=75, color='gray', linestyle='--', linewidth=1)
    ax.add_patch(patches.Rectangle((0,0),200,75,fill=False,edgecolor='red',linewidth=3))
    ax.axhline(y=375, color='gray', linestyle='--', linewidth=1)
    ax.set_xticks([]); ax.set_yticks([])

    img_b64, byte_len = fig_to_base64(fig)
    print("heatmap produced bytes:", byte_len)
    return jsonify({"img_base64": img_b64, "bytes": byte_len})

@app.route("/api/exploration_possession_plots", methods=["GET"])
def exploration_possession_plots():
    global uploaded_df
    if uploaded_df is None:
        return jsonify({"img_list": [], "error":"no uploaded_df"})

    df = uploaded_df.copy()
    if "possession_id" not in df.columns:
        return jsonify({"img_list": [], "error":"no possession_id"})

    img_list = []
    debug = []
    # group and generate
    for pid, sub in df.groupby("possession_id"):
        print("PID", pid, "shape", sub.shape)
        # convert and drop invalid rows
        sub = sub.copy()
        for col in ['x1','y1','x2','y2']:
            if col in sub.columns:
                sub[col] = pd.to_numeric(sub[col], errors='coerce')
        sub = sub.dropna(subset=['x1','y1','x2','y2'])
        if sub.empty:
            # create placeholder image saying no data
            fig, ax = plt.subplots(figsize=(4,8), dpi=120)
            ax.text(100,225,"No data for possession {}".format(pid), ha='center', va='center', fontsize=12, color='red')
            ax.axis('off')
            img_b64, byte_len = fig_to_base64(fig)
            img_list.append(img_b64)
            debug.append({"pid":pid,"status":"no_data","bytes":byte_len})
            continue

        fig, ax = plt.subplots(figsize=(4,8), dpi=120)
        ax.set_xlim(0,200); ax.set_ylim(0,450); ax.invert_yaxis()
        # draw passes
        for idx, row in sub.iterrows():
            x1,y1,x2,y2 = row['x1'], row['y1'], row['x2'], row['y2']
            pass_type = str(row.get('pass_type','Unknown'))
            color = {'Pass':'lightblue','Drop':'red','Throwaway':'red','Stall':'purple','Callahan Thrown':'darkred','Score':'green'}.get(pass_type,'black')
            # if last
            if idx == sub.index[-1]:
                ev = str(row.get('pass_type','')).lower()
                if ev == 'score': color='green'
                if ev in ['drop','throwaway']: color='red'
            ax.arrow(x1, y1, x2-x1, y2-y1, head_width=5, head_length=7, fc=color, ec=color, length_includes_head=True, alpha=0.85)
            ax.plot([x1], [y1], 'o', markersize=6, color='white', markeredgecolor='black')
            ax.plot([x2], [y2], 'o', markersize=6, color='white', markeredgecolor='black')
            ax.text(x1+2, y1+2, str(row.get('thrower','')), fontsize=14)
            ax.text(x2+2, y2+2, str(row.get('receiver','')), fontsize=14)

        # field
        ax.add_patch(patches.Rectangle((0,0),200,450,fill=False,edgecolor='black',linewidth=2))
        ax.axhline(y=75, color='gray', linestyle='--', linewidth=1)
        ax.add_patch(patches.Rectangle((0,0),200,75,fill=False,edgecolor='red',linewidth=3))
        ax.axhline(y=375, color='gray', linestyle='--', linewidth=1)
        ax.set_xticks([]); ax.set_yticks([])

        img_b64, byte_len = fig_to_base64(fig)
        img_list.append(img_b64)
        debug.append({"pid":pid,"status":"ok","bytes":byte_len})
    print("possession debug:", debug[:10])
    return jsonify({"img_list": img_list, "debug": debug})



if __name__ == '__main__':
    app.run(port=5001, debug=True)
