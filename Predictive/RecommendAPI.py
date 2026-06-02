#!/usr/bin/env python
# -*- coding: utf-8 -*-

from flask import Blueprint, request, jsonify
from Predictive.HybridRecommender import HybridRecommender
import logging
import traceback
from py2neo import Graph

# 配置日志
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 创建推荐系统蓝图
recommend_api = Blueprint('recommend_api', __name__)

# 全局推荐系统实例
recommender = None

def init_recommender():
    """
    初始化推荐系统
    """
    global recommender
    
    if recommender is None:
        try:
            logger.info("开始初始化推荐系统...")
            # 创建推荐系统实例
            recommender = HybridRecommender(cf_weight=0.4, cb_weight=0.6)
            
            # 连接到Neo4j数据库
            db_connected = recommender.connect_db(
                uri="bolt://localhost:7687", 
                auth=("neo4j", "hx201816")
            )
            
            if not db_connected:
                logger.error("推荐系统初始化失败: 无法连接到数据库")
                return False
            
            logger.info("推荐系统初始化成功")
            return True
        except Exception as e:
            error_msg = f"推荐系统初始化失败: {str(e)}"
            logger.error(error_msg)
            logger.error(traceback.format_exc())
            return False
    
    return True

@recommend_api.route('/symptoms', methods=['GET'])
def get_symptoms():
    """
    获取所有可用的症状列表
    """
    # 确保推荐系统已初始化
    if not init_recommender():
        return jsonify({
            'success': False,
            'message': '推荐系统初始化失败',
            'data': []
        })
    
    # 获取所有症状
    try:
        logger.info("正在获取症状列表...")
        all_symptoms = recommender.get_all_symptoms()
        
        logger.info(f"成功获取{len(all_symptoms)}个症状")
        return jsonify({
            'success': True,
            'message': '获取症状列表成功',
            'data': all_symptoms
        })
    except Exception as e:
        error_msg = f"获取症状列表失败: {str(e)}"
        logger.error(error_msg)
        logger.error(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': error_msg,
            'data': []
        })

@recommend_api.route('/disease', methods=['POST'])
def recommend_disease():
    """
    基于用户输入的症状推荐疾病
    """
    # 确保推荐系统已初始化
    if not init_recommender():
        return jsonify({
            'success': False,
            'message': '推荐系统初始化失败'
        })
    
    # 获取用户输入的症状
    try:
        request_data = request.get_json()
        
        if not request_data or 'symptoms' not in request_data:
            return jsonify({
                'success': False,
                'message': '请提供症状列表'
            })
        
        user_symptoms = request_data.get('symptoms', [])
        
        if not user_symptoms or not isinstance(user_symptoms, list):
            return jsonify({
                'success': False,
                'message': '症状列表不能为空，且必须是数组'
            })
        
        logger.info(f"收到推荐请求，症状: {', '.join(user_symptoms)}")
        
        # 获取推荐结果
        results = recommender.recommend(user_symptoms, top_n=10)
        
        # 检查结果
        if not results or (not results.get('hybrid') and not results.get('collaborative') and not results.get('content')):
            logger.warning("推荐结果为空")
            return jsonify({
                'success': True,
                'message': '未找到与输入症状匹配的疾病',
                'data': {
                    'collaborative': [],
                    'content': [],
                    'hybrid': []
                }
            })
        
        logger.info(f"推荐成功，找到 {len(results.get('hybrid', []))} 个混合推荐结果")
        return jsonify({
            'success': True,
            'message': '获取推荐成功',
            'data': results
        })
    except Exception as e:
        error_msg = f"疾病推荐失败: {str(e)}"
        logger.error(error_msg)
        logger.error(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': error_msg
        })

@recommend_api.route('/test', methods=['GET'])
def test_connection():
    """
    测试数据库连接和推荐系统是否正常工作
    """
    try:
        logger.info("正在测试数据库连接...")
        # 测试数据库连接
        graph = Graph("bolt://localhost:7687", auth=("neo4j", "hx201816"))
        
        # 查询症状数量
        symptom_count = graph.run("MATCH (s:Symptom) RETURN count(s) AS count").data()[0]['count']
        
        # 查询疾病数量
        disease_count = graph.run("MATCH (d:Disease) RETURN count(d) AS count").data()[0]['count']
        
        # 查询关系数量
        relation_count = graph.run("MATCH ()-[r]->() RETURN count(r) AS count").data()[0]['count']
        
        logger.info(f"连接测试成功: 症状={symptom_count}, 疾病={disease_count}, 关系={relation_count}")
        return jsonify({
            'success': True,
            'message': '连接测试成功',
            'data': {
                'symptoms': symptom_count,
                'diseases': disease_count,
                'relations': relation_count
            }
        })
    except Exception as e:
        error_msg = f'连接测试失败: {str(e)}'
        logger.error(error_msg)
        logger.error(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': error_msg
        })

# 在第一个请求之前初始化推荐系统
@recommend_api.before_app_request
def before_first_request():
    """
    在应用收到第一个请求时初始化推荐系统
    """
    # 仅在首次请求时尝试初始化
    global recommender
    if recommender is None:
        logger.info("收到首次请求，开始初始化推荐系统...")
        init_recommender()
