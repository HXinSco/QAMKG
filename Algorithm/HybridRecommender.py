#!/usr/bin/env python
# -*- coding: utf-8 -*-

from ContentBased import ContentBasedRecommender
from CollaborativeFiltering import CollaborativeFiltering
import numpy as np
import logging


class HybridRecommender:
    """混合推荐（动态权重调整）"""

    def __init__(self, cf_weight=0.6, cb_weight=0.4):
        self.cf_weight = cf_weight
        self.cb_weight = cb_weight
        self.cf = CollaborativeFiltering()
        self.cb = ContentBasedRecommender()

    def load_data(self, ratings_file, movies_file):
        """加载数据"""
        success_cf = self.cf.load_data(ratings_file)
        success_cb = self.cb.load_data(movies_file)
        return success_cf and success_cb

    def recommend(self, user_id, liked_movie_ids, top_n=10):
        # 动态权重策略（基于用户活跃度和偏好多样性）
        user_rating_count = len(liked_movie_ids)
        unique_genres = set()
        for movie_id in liked_movie_ids:
            if movie_id in self.cb.movie_ids:
                idx = self.cb.movie_ids.index(movie_id)
                genres = self.cb.movies.iloc[idx]['genres']
                unique_genres.update(genres)
        # 权重公式：偏好越多样，越依赖协同过滤
        diversity = len(unique_genres) / 10  # 假设最多10种类型
        self.cf_weight = min(0.8, 0.4 + diversity * 0.4)
        self.cb_weight = 1 - self.cf_weight

        cf_recs = self.cf.recommend(user_id, top_n)
        cb_recs = self.cb.recommend(liked_movie_ids, top_n)

        combined_scores = {}
        for i, movie_id in enumerate(cf_recs):
            combined_scores[movie_id] = self.cf_weight * (top_n - i)
        for i, movie_id in enumerate(cb_recs):
            combined_scores[movie_id] = combined_scores.get(movie_id, 0) + self.cb_weight * (top_n - i)
        return [movie_id for movie_id, _ in sorted(combined_scores.items(), key=lambda x: x[1], reverse=True)[:top_n]]