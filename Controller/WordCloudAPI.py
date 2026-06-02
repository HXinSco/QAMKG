#!/usr/bin/env python
# -*- coding: utf-8 -*-

from flask import Blueprint, request, jsonify
from py2neo import Graph
import numpy as np
import random

# 创建词云蓝图
wordcloud_api = Blueprint('wordcloud_api', __name__)

# Neo4j 数据库连接配置
NEO4J_CONFIG = {
    "url": "bolt://localhost:7687",
    "auth": ("neo4j", "hx201816")#111111111111111
}

# 全局图数据库连接实例
graph_db = None

def initialize_graph_db():
    """
    初始化图数据库连接
    """
    global graph_db
    if graph_db is None:
        print("正在连接Neo4j数据库...")
        try:
            graph_db = Graph(NEO4J_CONFIG["url"], auth=NEO4J_CONFIG["auth"])
            print("Neo4j数据库连接成功")
            return True
        except Exception as e:
            print(f"Neo4j数据库连接失败: {str(e)}")
            return False
    return True

@wordcloud_api.route('/data', methods=['GET'])
def get_wordcloud_data():
    """
    获取词云数据
    
    请求参数:
        type: 节点类型，可选值为 Disease, Symptom, Drug, Food, Check, Department, Producer, all
        
    返回:
        词云数据和统计信息
    """
    try:
        # 确保数据库已连接
        if not initialize_graph_db():
            return jsonify({
                'success': False,
                'message': '数据库连接失败',
                'words': [],
                'counts': {}
            })
        
        # 获取参数
        entity_type = request.args.get('type', 'all')
        
        # 获取统计数据
        counts = {}
        
        try:
            # 统计各类型节点数量
            count_query = """
            MATCH (n)
            WHERE n:Disease OR n:Symptom OR n:Drug OR n:Food OR n:Check OR n:Department OR n:Producer
            RETURN labels(n)[0] as type, count(n) as count
            """
            count_results = graph_db.run(count_query).data()
            
            for result in count_results:
                counts[result['type']] = result['count']
            
            # 统计关系数量
            relation_count_query = """
            MATCH ()-[r]->()
            RETURN count(r) as count
            """
            relation_count = graph_db.run(relation_count_query).data()
            if relation_count and len(relation_count) > 0:
                counts['relationships'] = relation_count[0]['count']
            else:
                counts['relationships'] = 0
        except Exception as e:
            print(f"统计数据查询失败: {str(e)}")
            counts = {
                'Disease': 0,
                'Symptom': 0,
                'Drug': 0,
                'Food': 0,
                'Check': 0,
                'Department': 0,
                'Producer': 0,
                'relationships': 0
            }
        
        # 获取词云数据
        try:
            if entity_type != 'all':
                word_query = f"""
                MATCH (n:{entity_type})
                WITH n, COUNT {{ (n)--() }} AS rel_count 
                WHERE rel_count > 0  
                RETURN n.name as name, rel_count as value, '{entity_type}' as category
                ORDER BY value DESC
                LIMIT 300
                """ #WITH n, COUNT {{ (n)--() }} AS rel_count有改动：size()——>count{{}}
            else:
                word_query = """
                MATCH (n)
                WHERE (n:Disease OR n:Symptom OR n:Drug OR n:Food OR n:Check OR n:Department OR n:Producer)
                WITH n, COUNT { (n)--() } AS rel_count, labels(n)[0] AS category
                WHERE rel_count > 0
                RETURN n.name as name, rel_count as value, category
                ORDER BY value DESC
                LIMIT 300
                """
            
            word_results = graph_db.run(word_query).data()
        except Exception as e:
            print(f"词云数据查询失败: {str(e)}")
            word_results = []
        
        # 处理词云数据
        words = []
        for result in word_results:
            if not result.get('name'):
                continue
            
            # 确保value至少为1
            value = max(1, result.get('value', 1))
            category = result.get('category', 'Unknown')
            
            words.append({
                'name': result['name'],
                'value': value,
                'category': category
            })
        
        # 返回数据
        return jsonify({
            'success': True,
            'words': words,
            'counts': counts
        })
    except Exception as e:
        print(f"获取词云数据失败: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'获取词云数据失败: {str(e)}',
            'words': [],
            'counts': {
                'Disease': 0,
                'Symptom': 0,
                'Drug': 0,
                'Food': 0,
                'Check': 0,
                'Department': 0,
                'Producer': 0,
                'relationships': 0
            }
        })

