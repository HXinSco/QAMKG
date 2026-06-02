#!/usr/bin/env python
# -*- coding: utf-8 -*-

from Predictive.CollaborativeFiltering import CollaborativeFiltering
from Predictive.ContentBased import ContentBasedRecommender
import numpy as np
import pandas as pd
import logging
from py2neo import Graph

class HybridRecommender:
    """混合推荐算法，结合协同过滤和基于内容的推荐"""
    
    def __init__(self, cf_weight=0.4, cb_weight=0.6, graph_db=None):
        """
        初始化混合推荐系统
        
        Args:
            cf_weight: 协同过滤结果的权重
            cb_weight: 基于内容推荐结果的权重
            graph_db: Neo4j图数据库连接实例
        """
        self.cf_weight = cf_weight
        self.cb_weight = cb_weight
        self.graph_db = graph_db
        
        # 初始化两个推荐器
        self.cf_recommender = CollaborativeFiltering(graph_db)
        self.cb_recommender = ContentBasedRecommender(graph_db)
        
        # 确保权重和为1
        total_weight = cf_weight + cb_weight
        if total_weight != 1.0:
            self.cf_weight = cf_weight / total_weight
            self.cb_weight = cb_weight / total_weight
    
    def connect_db(self, uri="bolt://localhost:7687", auth=("neo4j", "hx201816")):
        """
        连接到Neo4j数据库
        
        Args:
            uri: Neo4j数据库URI
            auth: 认证信息，格式为(username, password)
        """
        try:
            # 连接图数据库
            self.graph_db = Graph(uri, auth=auth)
            
            # 为两个推荐器设置数据库连接
            self.cf_recommender.graph_db = self.graph_db
            self.cb_recommender.graph_db = self.graph_db
            
            # 预先构建数据模型
            self.cf_recommender.build_matrix()
            self.cb_recommender.build_features()
            
            return True
        except Exception as e:
            logging.error(f"连接Neo4j数据库失败: {e}")
            return False
    
    def get_all_symptoms(self):
        """
        获取系统中所有的症状列表
        
        Returns:
            症状名称列表
        """
        if not self.cf_recommender.symptoms:
            if not self.cf_recommender.build_matrix():
                return []
        
        return self.cf_recommender.symptoms
    
    def recommend(self, user_symptoms, top_n=10):
        """
        基于用户输入的症状，提供混合推荐结果
        
        Args:
            user_symptoms: 用户输入的症状列表
            top_n: 返回的推荐数量
            
        Returns:
            包含协同过滤、基于内容和混合推荐结果的字典
        """
        try:
            # 确保用户输入了有效的症状
            if not user_symptoms:
                return {
                    'collaborative': [],
                    'content': [],
                    'hybrid': []
                }
            
            # 确保数据模型已经构建
            if self.cf_recommender.disease_symptom_matrix is None:
                self.cf_recommender.build_matrix()
            
            if not self.cb_recommender.disease_features:
                self.cb_recommender.build_features()
            
            # 获取协同过滤推荐结果
            cf_results = self.cf_recommender.recommend(user_symptoms, top_n=20)
            
            # 获取基于内容的推荐结果
            cb_results = self.cb_recommender.recommend(user_symptoms, top_n=20)
            
            # 根据两种算法的结果数量动态调整权重
            cf_count = len(cf_results)
            cb_count = len(cb_results)
            
            # 调整权重，根据结果数量决定权重分配
            if cf_count == 0 and cb_count == 0:
                return {
                    'collaborative': [],
                    'content': [],
                    'hybrid': []
                }
            elif cf_count == 0:
                # 如果协同过滤没有结果，则只使用基于内容的结果
                return {
                    'collaborative': [],
                    'content': cb_results[:top_n],
                    'hybrid': cb_results[:top_n]
                }
            elif cb_count == 0:
                # 如果基于内容没有结果，则只使用协同过滤的结果
                return {
                    'collaborative': cf_results[:top_n],
                    'content': [],
                    'hybrid': cf_results[:top_n]
                }
            
            # 根据结果数量动态调整权重
            total_count = cf_count + cb_count
            dynamic_cf_weight = cf_count / total_count * 0.5 + 0.25  # 权重在0.25-0.75之间
            dynamic_cb_weight = 1 - dynamic_cf_weight
            
            # 合并结果，构建疾病到得分的映射
            disease_scores = {}
            
            # 处理协同过滤结果
            for item in cf_results:
                disease = item['name']
                cf_score = item['score']
                matched_symptoms = item.get('matched_symptoms', 0)
                matched_ratio = item.get('matched_ratio', 0)
                
                if disease not in disease_scores:
                    disease_scores[disease] = {
                        'cf_score': 0,
                        'cb_score': 0,
                        'matched_symptoms': matched_symptoms,
                        'matched_ratio': matched_ratio,
                        'details': item
                    }
                
                disease_scores[disease]['cf_score'] = cf_score
            
            # 处理基于内容的推荐结果
            for item in cb_results:
                disease = item['name']
                cb_score = item['score']
                matched_symptoms = item.get('matched_symptoms', 0)
                matched_ratio = item.get('matched_ratio', 0)
                
                if disease not in disease_scores:
                    disease_scores[disease] = {
                        'cf_score': 0,
                        'cb_score': 0,
                        'matched_symptoms': matched_symptoms,
                        'matched_ratio': matched_ratio,
                        'details': item
                    }
                else:
                    # 保留匹配症状数量的最大值
                    if matched_symptoms > disease_scores[disease]['matched_symptoms']:
                        disease_scores[disease]['matched_symptoms'] = matched_symptoms
                    # 保留匹配比例的最大值
                    if matched_ratio > disease_scores[disease]['matched_ratio']:
                        disease_scores[disease]['matched_ratio'] = matched_ratio
                    # 保留更详细的信息
                    disease_scores[disease]['details'].update(item)
                
                disease_scores[disease]['cb_score'] = cb_score
            
            # 计算混合得分
            hybrid_results = []
            
            for disease, scores in disease_scores.items():
                cf_score = float(scores['cf_score'])  # 确保是标量
                cb_score = float(scores['cb_score'])  # 确保是标量
                matched_symptoms = scores['matched_symptoms']
                matched_ratio = scores['matched_ratio']
                
                # 动态加权融合
                hybrid_score = (dynamic_cf_weight * cf_score) + (dynamic_cb_weight * cb_score)
                
                # 对于两种算法都有得分的疾病，给予额外奖励
                if cf_score > 0 and cb_score > 0:
                    # 基于两种得分的协调程度给予额外奖励
                    if abs(cf_score - cb_score) < 0.2:  # 两个算法得分接近
                        # 协调性奖励
                        hybrid_score += 0.15
                    elif abs(cf_score - cb_score) < 0.4:  # 中等协调性
                        hybrid_score += 0.1
                    else:  # 低协调性
                        hybrid_score += 0.05
                
                # 基于匹配症状数量和比例的额外奖励
                if matched_ratio > 0.8:  # 高匹配率
                    hybrid_score += 0.15
                elif matched_ratio > 0.6:  # 中等匹配率
                    hybrid_score += 0.1
                elif matched_ratio > 0.4:  # 低匹配率
                    hybrid_score += 0.05
                
                # 处理两个算法得分差异较大的情况
                if cf_score > 0.7 and cb_score < 0.3:
                    # 协同过滤强，内容推荐弱，增加协同过滤权重
                    hybrid_score = 0.8 * cf_score + 0.2 * cb_score
                elif cb_score > 0.7 and cf_score < 0.3:
                    # 内容推荐强，协同过滤弱，增加内容推荐权重
                    hybrid_score = 0.2 * cf_score + 0.8 * cb_score
                
                result = scores['details'].copy()
                result['score'] = float(hybrid_score)  # 确保是标量
                result['matched_symptoms'] = matched_symptoms
                result['matched_ratio'] = matched_ratio
                hybrid_results.append(result)
            
            # 按得分降序排序
            hybrid_results.sort(key=lambda x: x['score'], reverse=True)
            
            # 构造返回结果
            return {
                'collaborative': cf_results[:top_n],
                'content': cb_results[:top_n],
                'hybrid': hybrid_results[:top_n]
            }
        except Exception as e:
            logging.error(f"混合推荐失败: {e}")
            import traceback
            logging.error(traceback.format_exc())
            # 返回空结果
            return {
                'collaborative': [],
                'content': [],
                'hybrid': []
            }
    
    def tune_weights(self, symptoms_list, optimal_diseases=None):
        """
        调整推荐权重，以获得最佳的混合结果
        
        Args:
            symptoms_list: 症状列表的列表，用于测试不同情况
            optimal_diseases: 对应的最佳疾病结果，用于评估
            
        Returns:
            最佳的权重组合
        """
        if not optimal_diseases:
            return (self.cf_weight, self.cb_weight)
        
        best_weights = (self.cf_weight, self.cb_weight)
        best_precision = 0
        
        # 尝试不同的权重组合
        for cf_w in np.arange(0.2, 0.9, 0.1):
            cb_w = 1 - cf_w
            
            self.cf_weight = cf_w
            self.cb_weight = cb_w
            
            total_precision = 0
            
            # 对每组症状进行测试
            for i, symptoms in enumerate(symptoms_list):
                # 获取推荐结果
                results = self.recommend(symptoms, top_n=10)
                hybrid_results = results['hybrid']
                
                # 计算Top-N准确率
                correct_count = 0
                for res in hybrid_results[:5]:  # 只考虑前5个结果
                    if res['name'] in optimal_diseases[i]:
                        correct_count += 1
                
                precision = correct_count / min(5, len(optimal_diseases[i]))
                total_precision += precision
            
            # 计算平均准确率
            avg_precision = total_precision / len(symptoms_list)
            
            # 如果当前权重组合比之前的更好，则更新
            if avg_precision > best_precision:
                best_precision = avg_precision
                best_weights = (cf_w, cb_w)
        
        # 恢复到最佳权重
        self.cf_weight, self.cb_weight = best_weights
        
        return best_weights


