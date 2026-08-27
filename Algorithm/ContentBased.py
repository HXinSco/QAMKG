#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import logging


class ContentBasedRecommender:
    """基于内容的推荐（修正版）"""

    def __init__(self):
        self.movie_features = None
        self.movie_ids = []
        self.tfidf_vectorizer = None

    def load_data(self, movies_file):
        """加载数据并构建特征矩阵（修复字段解析逻辑）"""
        try:
            movies = pd.read_csv(movies_file, encoding='utf-8')

            # 修正 genres 处理：确保始终为列表
            movies['genres'] = movies['genres'].fillna('')
            movies['genres'] = movies['genres'].str.split('|')

            # 修正导演和演员提取逻辑（假设标题中无导演/演员信息，需从其他字段获取）
            # 此处假设数据集中没有独立导演和演员列，暂时移除相关特征
            # movies['director'] = ... （需根据实际数据调整）
            # movies['actors'] = ...  （需根据实际数据调整）

            # 仅使用类型和年份作为特征
            movies['year'] = movies['title'].str.extract(r'\((\d{4})\)').fillna(2000).astype(int)
            movies['combined_features'] = movies.apply(
                lambda row: f"{' '.join(row['genres'])} {row['year']}",
                axis=1
            )

            # 生成 TF-IDF 特征
            self.tfidf_vectorizer = TfidfVectorizer(stop_words='english', max_features=10000)
            self.movie_features = self.tfidf_vectorizer.fit_transform(movies['combined_features'])
            self.movie_ids = movies['movieId'].tolist()
            return True
        except Exception as e:
            logging.error(f"内容推荐加载失败: {e}")
            return False

    def recommend(self, liked_movie_ids, top_n=10):
        """生成Top-N推荐"""
        if self.movie_features is None:
            return []
        user_profile = np.zeros(self.movie_features.shape[1])
        valid_movies = 0
        for movie_id in liked_movie_ids:
            if movie_id in self.movie_ids:
                idx = self.movie_ids.index(movie_id)
                user_profile += self.movie_features[idx].toarray().flatten()
                valid_movies += 1
        if valid_movies == 0:
            return []
        user_profile /= valid_movies
        similarities = cosine_similarity([user_profile], self.movie_features)[0]
        top_indices = np.argsort(similarities)[::-1][:top_n + len(liked_movie_ids)]
        return [self.movie_ids[i] for i in top_indices if self.movie_ids[i] not in liked_movie_ids][:top_n]