#!/usr/bin/env python
# -*- coding: utf-8 -*-

import numpy as np
import pandas as pd
from py2neo import Graph
from scipy.spatial.distance import cosine
import logging

class ContentBasedRecommender:
    """基于内容的疾病推荐系统"""
    
    def __init__(self, graph_db=None):
        """
        初始化基于内容的推荐器
        
        Args:
            graph_db: Neo4j图数据库连接实例
        """
        self.graph_db = graph_db
        self.disease_features = {}  # 疾病特征字典
        self.symptoms = []  # 所有症状列表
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
    
    def build_features(self):
        """
        从图数据库构建疾病特征
        """
        if not self.graph_db:
            logging.error("未连接到数据库")
            return False
        
        try:
            # 获取所有症状并添加IDF权重
            symptoms_query = """
            MATCH (s:Symptom)<-[r:has_symptom]-(d:Disease)
            WITH s.name AS symptom, count(d) AS disease_count
            RETURN symptom, disease_count
            ORDER BY symptom
            """
            symptoms_result = self.graph_db.run(symptoms_query).data()
            self.symptoms = []
            self.symptom_weights = {}  # 添加IDF权重
            
            total_diseases_query = "MATCH (d:Disease) RETURN count(d) AS count"
            total_diseases = self.graph_db.run(total_diseases_query).data()[0]['count']
            
            for record in symptoms_result:
                symptom = record['symptom']
                disease_count = record['disease_count']
                self.symptoms.append(symptom)
                
                # 计算症状的IDF (Inverse Document Frequency)
                idf = np.log(total_diseases / (disease_count + 1)) + 1
                self.symptom_weights[symptom] = idf
            
            # 获取所有疾病及相关特征
            diseases_query = """
            MATCH (d:Disease)
            OPTIONAL MATCH (d)-[:belongs_to]->(dept:Department)
            RETURN d.name AS disease, d.desc AS description, 
                   d.cause AS cause, d.prevent AS prevent,
                   d.easy_get AS easy_get, d.cure_way AS cure_way,
                   collect(distinct dept.name) AS departments
            """
            diseases_result = self.graph_db.run(diseases_query).data()
            
            # 初始化疾病特征字典
            self.disease_features = {}
            self.disease_details = {}
            
            for record in diseases_result:
                disease_name = record['disease']
                
                # 存储疾病基本信息
                self.disease_details[disease_name] = {
                    'name': disease_name,
                    'desc': record['description'] if record['description'] else "",
                    'cause': record['cause'] if record['cause'] else "",
                    'prevent': record['prevent'] if record['prevent'] else "",
                    'easy_get': record['easy_get'] if record['easy_get'] else "",
                    'cure_way': record['cure_way'] if record['cure_way'] else "",
                    'departments': record['departments']
                }
                
                # 初始化特征向量，包括症状和其他属性
                features = {
                    'symptoms': np.zeros(len(self.symptoms)),
                    'tfidf_symptoms': np.zeros(len(self.symptoms)),  # TF-IDF加权的症状向量
                    'departments': record['departments'],
                    'property_count': 0,
                    'text_features': []  # 存储文本特征
                }
                
                # 将文本特征添加到列表，稍后处理
                if record['description']:
                    features['text_features'].append(record['description'])
                if record['cause']:
                    features['text_features'].append(record['cause'])
                if record['prevent']:
                    features['text_features'].append(record['prevent'])
                
                self.disease_features[disease_name] = features
            
            # 填充症状特征
            symptoms_relation_query = """
            MATCH (d:Disease)-[r:has_symptom]->(s:Symptom)
            RETURN d.name AS disease, s.name AS symptom, 
                   CASE WHEN r.main_symptom IS NOT NULL AND r.main_symptom = true THEN 2.0 ELSE 1.0 END AS weight
            """
            symptoms_relations = self.graph_db.run(symptoms_relation_query).data()
            
            # 根据疾病构建症状计数
            disease_symptom_counts = {}
            for relation in symptoms_relations:
                disease = relation['disease']
                if disease not in disease_symptom_counts:
                    disease_symptom_counts[disease] = 0
                disease_symptom_counts[disease] += 1
            
            # 填充症状矩阵
            for relation in symptoms_relations:
                disease = relation['disease']
                symptom = relation['symptom']
                weight = relation['weight']  # 主要症状权重更高
                
                if disease in self.disease_features and symptom in self.symptoms:
                    symptom_idx = self.symptoms.index(symptom)
                    # 基础症状权重
                    self.disease_features[disease]['symptoms'][symptom_idx] = weight
                    
                    # TF-IDF权重 = TF * IDF
                    # TF: 症状在疾病中的权重 / 疾病所有症状数量
                    tf = weight / disease_symptom_counts.get(disease, 1)
                    # IDF: 从前面计算的字典中获取
                    idf = self.symptom_weights.get(symptom, 1.0)
                    self.disease_features[disease]['tfidf_symptoms'][symptom_idx] = tf * idf
            
            # 获取疾病的并发症
            complications_query = """
            MATCH (d:Disease)-[:acompany_with]->(d2:Disease)
            RETURN d.name AS disease, collect(d2.name) AS complications
            """
            complications_result = self.graph_db.run(complications_query).data()
            
            for record in complications_result:
                disease = record['disease']
                if disease in self.disease_features:
                    self.disease_features[disease]['complications'] = record['complications']
                    self.disease_features[disease]['property_count'] += len(record['complications'])
            
            # 获取每个疾病相关的药物和症状数量
            for disease in self.disease_features:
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
            logging.error(f"构建疾病特征失败: {e}")
            return False
    
    def recommend(self, user_symptoms, top_n=10):
        """
        基于用户输入的症状，推荐最相关的疾病
        
        Args:
            user_symptoms: 用户输入的症状列表
            top_n: 返回的推荐数量
            
        Returns:
            推荐的疾病列表
        """
        if not self.disease_features:
            if not self.build_features():
                return []
        
        # 创建用户症状向量
        user_vector = np.zeros(len(self.symptoms))
        valid_symptoms = 0  # 记录有效症状数量
        
        for symptom in user_symptoms:
            if symptom in self.symptoms:
                symptom_idx = self.symptoms.index(symptom)
                user_vector[symptom_idx] = 1
                valid_symptoms += 1
        
        # 如果没有有效症状，返回空结果
        if valid_symptoms == 0:
            return []
        
        # 创建用户症状的TF-IDF向量
        user_tfidf_vector = np.zeros(len(self.symptoms))
        for symptom in user_symptoms:
            if symptom in self.symptoms:
                symptom_idx = self.symptoms.index(symptom)
                # 使用预先计算的IDF值
                user_tfidf_vector[symptom_idx] = self.symptom_weights.get(symptom, 1.0) / valid_symptoms
        
        # 计算相似度分数
        similarity_scores = []
        
        # 首先获取包含用户症状的疾病
        candidate_diseases = []
        for disease, features in self.disease_features.items():
            # 检查是否有匹配的症状
            has_common_symptom = False
            for symptom in user_symptoms:
                if symptom in self.symptoms:
                    symptom_idx = self.symptoms.index(symptom)
                    if features['symptoms'][symptom_idx] > 0:
                        has_common_symptom = True
                        break
            
            if has_common_symptom:
                candidate_diseases.append(disease)
        
        # 如果没有候选疾病，则考虑所有疾病
        if not candidate_diseases:
            candidate_diseases = list(self.disease_features.keys())
        
        for disease in candidate_diseases:
            features = self.disease_features[disease]
            disease_vector = features['symptoms']
            disease_tfidf_vector = features['tfidf_symptoms']
            
            # 跳过没有症状的疾病
            if np.sum(disease_vector) == 0:
                continue
            
            # 计算症状匹配率
            symptom_matches = np.sum(np.logical_and(disease_vector > 0, user_vector > 0))
            
            # 如果没有匹配的症状，跳过
            if symptom_matches == 0:
                continue
                
            user_symptom_count = np.sum(user_vector)
            disease_symptom_count = np.sum(disease_vector > 0)
            
            # 计算多种相似度
            # 1. 基础余弦相似度
            basic_cos_similarity = 1 - cosine(disease_vector, user_vector)
            
            # 2. TF-IDF加权的余弦相似度
            tfidf_cos_similarity = 1 - cosine(disease_tfidf_vector, user_tfidf_vector)
            
            # 3. Jaccard相似度
            intersection = np.sum(np.logical_and(disease_vector > 0, user_vector > 0))
            union = np.sum(np.logical_or(disease_vector > 0, user_vector > 0))
            jaccard = intersection / union if union > 0 else 0
            
            # 4. 用户症状覆盖率
            user_coverage = symptom_matches / user_symptom_count
            
            # 5. 疾病症状覆盖率
            disease_coverage = symptom_matches / disease_symptom_count
            
            # 组合得分 - 使用加权方法
            similarity = (0.25 * basic_cos_similarity +    # 基础余弦相似度
                         0.30 * tfidf_cos_similarity +    # TF-IDF余弦相似度
                         0.15 * jaccard +                # Jaccard相似度
                         0.20 * user_coverage +           # 用户症状覆盖率
                         0.10 * disease_coverage)         # 疾病症状覆盖率
            
            # 额外奖励
            # 如果匹配症状占用户输入症状的比例很高
            if user_coverage > 0.9:
                similarity += 0.15
            elif user_coverage > 0.7:
                similarity += 0.1
            elif user_coverage > 0.5:
                similarity += 0.05
                
            # 如果余弦相似度和Jaccard相似度都很高
            if basic_cos_similarity > 0.7 and jaccard > 0.5:
                similarity += 0.05
                
            # 加上科室匹配的额外奖励
            # 这里可以添加更多逻辑...
                
            if similarity > 0:  # 只保留相似度大于0的结果
                disease_info = self.disease_details.get(disease, {}).copy()
                disease_info['score'] = float(similarity)
                disease_info['matched_symptoms'] = int(symptom_matches)
                disease_info['matched_ratio'] = float(user_coverage)
                similarity_scores.append(disease_info)
        
        # 按相似度降序排序
        similarity_scores.sort(key=lambda x: x['score'], reverse=True)
        
        return similarity_scores[:top_n]


