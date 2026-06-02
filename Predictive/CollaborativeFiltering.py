#!/usr/bin/env python
# -*- coding: utf-8 -*-

import numpy as np
import pandas as pd
from scipy.spatial.distance import cosine
from py2neo import Graph
import logging

class CollaborativeFiltering:
    """基于用户-症状-疾病的协同过滤算法实现"""
    
    def __init__(self, graph_db=None):
        """
        初始化协同过滤推荐器
        
        Args:
            graph_db: Neo4j图数据库连接实例
        """
        self.graph_db = graph_db
        self.disease_symptom_matrix = None  # 疾病-症状矩阵
        self.diseases = []  # 所有疾病
        self.symptoms = []  # 所有症状
        self.disease_details = {}  # 疾病详情
        
    def connect_db(self, uri="bolt://localhost:7687", auth=("neo4j", "hx201816")):
        """
        连接到Neo4j数据库
        
        Args:
            uri: Neo4j数据库URI
            auth: 认证信息，格式为(username, password)
        """
        try:
            self.graph_db = Graph(uri, auth=auth)
            return True
        except Exception as e:
            logging.error(f"连接Neo4j数据库失败: {e}")
            return False
    
    def build_matrix(self):
        """
        从图数据库构建疾病-症状矩阵
        """
        if not self.graph_db:
            logging.error("未连接到数据库")
            return False
        
        try:
            # 获取所有症状
            symptoms_query = """
            MATCH (s:Symptom)
            RETURN s.name AS symptom
            ORDER BY symptom
            """
            symptoms_result = self.graph_db.run(symptoms_query).data()
            self.symptoms = [record['symptom'] for record in symptoms_result]
            
            # 获取所有疾病及其详情
            diseases_query = """
            MATCH (d:Disease)
            RETURN d.name AS disease, d.desc AS description
            ORDER BY disease
            """
            diseases_result = self.graph_db.run(diseases_query).data()
            self.diseases = []
            self.disease_details = {}
            
            for record in diseases_result:
                disease_name = record['disease']
                self.diseases.append(disease_name)
                self.disease_details[disease_name] = {
                    'name': disease_name,
                    'desc': record['description'] if record['description'] else ""
                }
            
            # 创建疾病-症状矩阵
            matrix = np.zeros((len(self.diseases), len(self.symptoms)))
            
            # 填充矩阵 - 获取疾病和症状的关系
            relation_query = """
            MATCH (d:Disease)-[r:has_symptom]->(s:Symptom)
            RETURN d.name AS disease, s.name AS symptom
            """
            relations = self.graph_db.run(relation_query).data()
            
            for relation in relations:
                disease_idx = self.diseases.index(relation['disease'])
                symptom_idx = self.symptoms.index(relation['symptom'])
                matrix[disease_idx, symptom_idx] = 1
            
            self.disease_symptom_matrix = matrix
            
            # 获取每个疾病相关的药物和症状数量
            for disease in self.diseases:
                # 获取相关症状数量
                symptom_count_query = """
                MATCH (d:Disease {name: $disease})-[:has_symptom]->(s:Symptom)
                RETURN count(s) AS symptom_count
                """
                symptom_count = self.graph_db.run(symptom_count_query, disease=disease).data()[0]['symptom_count']
                
                # 获取相关药品数量
                drug_count_query = """
                MATCH (d:Disease {name: $disease})-[:common_drug|recommand_drug]->(dr:Drug)
                RETURN count(dr) AS drug_count
                """
                drug_count = self.graph_db.run(drug_count_query, disease=disease).data()[0]['drug_count']
                
                self.disease_details[disease]['symptom_count'] = symptom_count
                self.disease_details[disease]['drug_count'] = drug_count
            
            return True
            
        except Exception as e:
            logging.error(f"构建疾病-症状矩阵失败: {e}")
            return False
    
    def calculate_similarity(self, user_symptoms):
        """
        计算用户输入症状与疾病之间的相似度
        
        Args:
            user_symptoms: 用户输入的症状列表
            
        Returns:
            疾病推荐列表，按相似度降序排列
        """
        if self.disease_symptom_matrix is None:
            if not self.build_matrix():
                return []
        
        # 创建用户症状向量
        user_vector = np.zeros(len(self.symptoms))
        valid_symptoms = 0  # 有效症状计数
        
        for symptom in user_symptoms:
            if symptom in self.symptoms:
                symptom_idx = self.symptoms.index(symptom)
                user_vector[symptom_idx] = 1
                valid_symptoms += 1
        
        # 如果没有有效症状，返回空列表
        if valid_symptoms == 0:
            return []
        
        # 计算疾病与用户症状的余弦相似度
        similarity_scores = []
        
        # 首先获取包含用户症状的疾病
        disease_with_symptoms = set()
        for symptom in user_symptoms:
            if symptom in self.symptoms:
                symptom_idx = self.symptoms.index(symptom)
                # 找到所有包含该症状的疾病
                for i, disease in enumerate(self.diseases):
                    if self.disease_symptom_matrix[i, symptom_idx] > 0:
                        disease_with_symptoms.add(i)
        
        # 如果没有包含用户症状的疾病，则使用所有疾病
        disease_indices = list(disease_with_symptoms) if disease_with_symptoms else range(len(self.diseases))
        
        for i in disease_indices:
            disease = self.diseases[i]
            disease_vector = self.disease_symptom_matrix[i]
            
            # 跳过没有症状的疾病
            if np.sum(disease_vector) == 0:
                continue
            
            # 1. 计算精确匹配症状数
            matched_symptoms = np.sum(np.logical_and(disease_vector > 0, user_vector > 0))
            
            # 如果没有匹配的症状，跳过
            if matched_symptoms == 0:
                continue
            
            # 2. 计算多种相似度指标
            # 基础余弦相似度
            cos_similarity = 1 - cosine(disease_vector, user_vector)
            
            # Jaccard相似度
            intersection = np.sum(np.logical_and(disease_vector > 0, user_vector > 0))
            union = np.sum(np.logical_or(disease_vector > 0, user_vector > 0))
            jaccard = intersection / union if union > 0 else 0
            
            # 计算症状覆盖率
            user_symptom_count = np.sum(user_vector)
            disease_symptom_count = np.sum(disease_vector > 0)
            
            # 用户症状在疾病中的覆盖率
            user_coverage = matched_symptoms / user_symptom_count
            
            # 疾病症状被用户提供的覆盖率
            disease_coverage = matched_symptoms / disease_symptom_count
            
            # 组合相似度 - 使用加权方法
            similarity = (0.4 * cos_similarity +  # 余弦相似度
                          0.2 * jaccard +         # Jaccard相似度
                          0.25 * user_coverage +  # 用户症状覆盖率
                          0.15 * disease_coverage) # 疾病症状覆盖率
            
            # 额外奖励：如果匹配症状占用户输入症状的比例很高
            if user_coverage > 0.8:
                similarity += 0.1
            
            # 如果余弦相似度和Jaccard相似度都很高
            if cos_similarity > 0.7 and jaccard > 0.5:
                similarity += 0.05
            
            # 创建结果对象
            if similarity > 0:  # 只保留有相似度的疾病
                disease_info = self.disease_details.get(disease, {}).copy()
                disease_info['score'] = float(similarity)
                disease_info['matched_symptoms'] = int(matched_symptoms)
                disease_info['matched_ratio'] = float(user_coverage)
                similarity_scores.append(disease_info)
        
        # 按相似度降序排序
        similarity_scores.sort(key=lambda x: x['score'], reverse=True)
        
        return similarity_scores[:20]  # 返回前20个相似的疾病
    
    def recommend(self, user_symptoms, top_n=10):
        """
        基于用户输入的症状推荐疾病
        
        Args:
            user_symptoms: 用户输入的症状列表
            top_n: 返回的推荐数量
            
        Returns:
            推荐的疾病列表
        """
        similarity_scores = self.calculate_similarity(user_symptoms)
        
        # 返回前top_n个推荐结果
        return similarity_scores[:top_n]


