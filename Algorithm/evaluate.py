# evaluate_all.py
import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from tqdm import tqdm
from ContentBased import ContentBasedRecommender
from CollaborativeFiltering import CollaborativeFiltering
from HybridRecommender import HybridRecommender

# 定义路径
BASE_DIR = r"D:\Anaconda3\pycharm\QAMKG\Algorithm"
DATA_DIR = os.path.join(BASE_DIR, "ml-latest-small")
RATINGS_PATH = os.path.join(DATA_DIR, "ratings.csv")
MOVIES_PATH = os.path.join(DATA_DIR, "movies.csv")

def load_test_data(ratings_file=RATINGS_PATH, threshold=4.0):
    """加载测试数据（优化阈值）"""
    ratings = pd.read_csv(ratings_file)
    # 过滤高评分电影（阈值设为用户评分中位数）
    user_median_ratings = ratings.groupby('userId')['rating'].median().reset_index()
    test_data = {}
    for user_id in ratings['userId'].unique():
        median_rating = user_median_ratings[user_median_ratings['userId'] == user_id]['rating'].values[0]
        user_ratings = ratings[(ratings['userId'] == user_id) & (ratings['rating'] >= median_rating)]
        test_data[user_id] = user_ratings['movieId'].tolist()
    return test_data

def evaluate(recommender, test_data, top_n):
    """评估函数（优化指标计算）"""
    precisions, recalls, f1s = [], [], []
    for user_id, true_positives in tqdm(test_data.items(), desc=f"评估 {recommender.__class__.__name__} (Top-{top_n})", leave=False):
        if isinstance(recommender, HybridRecommender):
            liked_movie_ids = test_data.get(user_id, [])[:10]  # 增加输入历史数量
            recommendations = recommender.recommend(user_id, liked_movie_ids, top_n)
        elif isinstance(recommender, CollaborativeFiltering):
            recommendations = recommender.recommend(user_id, top_n)
        elif isinstance(recommender, ContentBasedRecommender):
            liked_movie_ids = test_data.get(user_id, [])[:10]
            recommendations = recommender.recommend(liked_movie_ids, top_n)
        else:
            continue
        # 计算指标（处理空推荐列表）
        if len(recommendations) == 0:
            continue
        hits = len(set(recommendations) & set(true_positives))
        precision = hits / len(recommendations)
        recall = hits / len(true_positives) if len(true_positives) > 0 else 0
        f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
        precisions.append(precision)
        recalls.append(recall)
        f1s.append(f1)
    return {
        'precision': np.round(np.mean(precisions), 4),
        'recall': np.round(np.mean(recalls), 4),
        'f1': np.round(np.mean(f1s), 4)
    }

def plot_metrics(metrics, top_n_values):
    """绘制多指标对比图"""
    plt.figure(figsize=(15, 5))

    plt.subplot(1, 3, 1)
    plt.plot(top_n_values, metrics['CF']['precision'], label='CF', marker='o')
    plt.plot(top_n_values, metrics['CB']['precision'], label='CB', marker='s')
    plt.plot(top_n_values, metrics['Hybrid']['precision'], label='Hybrid', marker='^')
    plt.title('Precision@N')
    plt.xlabel('Top-N')
    plt.ylabel('Score')
    plt.legend()

    plt.subplot(1, 3, 2)
    plt.plot(top_n_values, metrics['CF']['recall'], label='CF', marker='o')
    plt.plot(top_n_values, metrics['CB']['recall'], label='CB', marker='s')
    plt.plot(top_n_values, metrics['Hybrid']['recall'], label='Hybrid', marker='^')
    plt.title('Recall@N')
    plt.xlabel('Top-N')
    plt.ylabel('Score')

    plt.subplot(1, 3, 3)
    plt.plot(top_n_values, metrics['CF']['f1'], label='CF', marker='o')
    plt.plot(top_n_values, metrics['CB']['f1'], label='CB', marker='s')
    plt.plot(top_n_values, metrics['Hybrid']['f1'], label='Hybrid', marker='^')
    plt.title('F1@N')
    plt.xlabel('Top-N')
    plt.ylabel('Score')

    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    # 初始化推荐器
    cf = CollaborativeFiltering()
    cb = ContentBasedRecommender()
    hybrid = HybridRecommender()

    # 加载数据
    cf.load_data(RATINGS_PATH)
    cb.load_data(MOVIES_PATH)
    hybrid.load_data(RATINGS_PATH, MOVIES_PATH)

    # 加载测试数据
    test_data = load_test_data(RATINGS_PATH)

    # 定义评估的Top-N值
    top_n_values = [5, 10, 15, 20]
    metrics = {
        'CF': {'precision': [], 'recall': [], 'f1': []},
        'CB': {'precision': [], 'recall': [], 'f1': []},
        'Hybrid': {'precision': [], 'recall': [], 'f1': []}
    }

    # 全局进度条
    for n in top_n_values:
        print(f"正在评估 Top-{n}...")
        metrics['CF']['precision'].append(evaluate(cf, test_data, n)['precision'])
        metrics['CF']['recall'].append(evaluate(cf, test_data, n)['recall'])
        metrics['CF']['f1'].append(evaluate(cf, test_data, n)['f1'])

        metrics['CB']['precision'].append(evaluate(cb, test_data, n)['precision'])
        metrics['CB']['recall'].append(evaluate(cb, test_data, n)['recall'])
        metrics['CB']['f1'].append(evaluate(cb, test_data, n)['f1'])

        metrics['Hybrid']['precision'].append(evaluate(hybrid, test_data, n)['precision'])
        metrics['Hybrid']['recall'].append(evaluate(hybrid, test_data, n)['recall'])
        metrics['Hybrid']['f1'].append(evaluate(hybrid, test_data, n)['f1'])

    # 输出结果
    print("\n=== 评估结果 ===")
    for algo in ['CF', 'CB', 'Hybrid']:
        print(f"{algo}:")
        print(f"  Precision@N: {metrics[algo]['precision']}")
        print(f"  Recall@N:    {metrics[algo]['recall']}")
        print(f"  F1@N:        {metrics[algo]['f1']}\n")

    # 绘图
    plot_metrics(metrics, top_n_values)