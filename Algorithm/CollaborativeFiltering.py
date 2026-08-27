#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import pandas as pd
from surprise import Dataset, Reader, SVDpp
from surprise.model_selection import train_test_split
import logging


class CollaborativeFiltering:
    """协同过滤（SVD++优化版）"""

    def __init__(self):
        self.trainset = None
        self.model = None

    def load_data(self, ratings_file):
        """加载数据并训练模型"""
        try:
            ratings = pd.read_csv(ratings_file)
            reader = Reader(rating_scale=(1, 5))
            data = Dataset.load_from_df(ratings[['userId', 'movieId', 'rating']], reader)
            self.trainset, _ = train_test_split(data, test_size=0.2)
            self.model = SVDpp(
                n_factors=30,  # 减少隐因子数量，防止过拟合
                n_epochs=50,  # 增加训练轮次
                lr_all=0.007,  # 调整学习率
                reg_all=0.06,  # 增强正则化
                random_state=42  # 固定随机种子
            )
            self.model.fit(self.trainset)
            return True
        except Exception as e:
            logging.error(f"协同过滤训练失败: {e}")
            return False

    def recommend(self, user_id, top_n=10):
        """生成Top-N推荐"""
        if not self.model:
            return []
        user_ratings = self.trainset.ur[self.trainset.to_inner_uid(user_id)]
        rated_movies = [self.trainset.to_raw_iid(iid) for (iid, _) in user_ratings]
        all_movies = self.trainset.all_items()
        unrated_movies = [self.trainset.to_raw_iid(iid) for iid in all_movies if iid not in rated_movies]
        predictions = [self.model.predict(user_id, movie_id) for movie_id in unrated_movies]
        return [pred.iid for pred in sorted(predictions, key=lambda x: x.est, reverse=True)[:top_n]]