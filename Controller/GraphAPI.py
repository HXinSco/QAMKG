#!/usr/bin/env python
# -*- coding: utf-8 -*-

from flask import Blueprint, request, jsonify
from py2neo import Graph, Node, Relationship

# 创建图谱管理蓝图
graph_api = Blueprint('graph_api', __name__)

# Neo4j 数据库连接配置
NEO4J_CONFIG = {
    "url": "bolt://localhost:7687",
    "auth": ("neo4j", "hx201816")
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

@graph_api.route('/data', methods=['GET'])
def get_graph_data():
    """
    获取知识图谱数据

    返回:
        图谱节点和关系数据
    """
    try:
        # 确保数据库已连接
        if not initialize_graph_db():
            return jsonify({
                'success': False,
                'message': '数据库连接失败',
                'nodes': [],
                'links': []
            })

        # 获取查询参数
        limit = request.args.get('limit', default=200, type=int)
        
        # 首先获取一定数量的疾病节点作为中心节点
        query_disease_nodes = """
        MATCH (n:Disease)
        RETURN id(n) as id
        LIMIT $limit
        """
        disease_nodes_result = graph_db.run(query_disease_nodes, limit=limit).data()
        
        if not disease_nodes_result:
            return jsonify({
                'success': False,
                'message': '未找到疾病节点',
                'nodes': [],
                'links': []
            })
        
        # 从这些疾病节点出发，获取与它们有关的所有关系
        disease_ids = [node['id'] for node in disease_nodes_result]
        disease_ids_param = ','.join([str(id) for id in disease_ids])
        
        # 获取这些疾病节点的一度关系及相连节点
        query_related = f"""
        MATCH (disease)-[r]->(target)
        WHERE id(disease) IN [{disease_ids_param}]
        RETURN id(disease) as source, id(target) as target, type(r) as type, 
               labels(disease) as source_labels, labels(target) as target_labels,
               disease.name as source_name, target.name as target_name
        LIMIT 1000
        """
        relationships_result = graph_db.run(query_related).data()
        
        # 收集所有节点ID（包括疾病节点和相关节点）
        all_node_ids = set()
        for rel in relationships_result:
            all_node_ids.add(rel['source'])
            all_node_ids.add(rel['target'])
        
        # 构建节点映射
        nodes_map = {}
        for rel in relationships_result:
            if rel['source'] not in nodes_map:
                source_type = rel['source_labels'][0] if rel['source_labels'] else "Unknown"
                nodes_map[rel['source']] = {
                    'id': str(rel['source']),
                    'name': rel['source_name'],
                    'category': source_type,
                    'symbolSize': 40 if source_type == 'Disease' else 30
                }
            
            if rel['target'] not in nodes_map:
                target_type = rel['target_labels'][0] if rel['target_labels'] else "Unknown"
                nodes_map[rel['target']] = {
                    'id': str(rel['target']),
                    'name': rel['target_name'],
                    'category': target_type,
                    'symbolSize': 40 if target_type == 'Disease' else 30
                }
        
        # 构建返回的节点和关系列表
        nodes = list(nodes_map.values())
        links = []
        for rel in relationships_result:
            links.append({
                'source': str(rel['source']),
                'target': str(rel['target']),
                'name': rel['type']
            })
        
        return jsonify({
            'success': True,
            'nodes': nodes,
            'links': links
        })
    except Exception as e:
        print(f"获取图谱数据失败: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'获取图谱数据失败: {str(e)}',
            'nodes': [],
            'links': []
        })

@graph_api.route('/filter', methods=['POST'])
def filter_graph_data():
    """
    根据条件筛选图谱数据

    请求参数:
        entityType: 实体类型筛选
        relationType: 关系类型筛选
        searchTerm: 搜索关键词

    返回:
        筛选后的图谱数据
    """
    try:
        # 确保数据库已连接
        if not initialize_graph_db():
            return jsonify({
                'success': False,
                'message': '数据库连接失败',
                'nodes': [],
                'links': []
            })

        # 获取筛选条件
        data = request.get_json()
        entity_type = data.get('entityType')
        relation_type = data.get('relationType')
        search_term = data.get('searchTerm')

        # 构建查询条件
        node_conditions = []
        query_params = {}
        
        # 构建节点类型筛选条件
        entity_label = ""
        if entity_type and entity_type != 'all':
            entity_label = f":{entity_type}"
            node_conditions.append(f"n{entity_label}")
        
        # 构建搜索词筛选条件
        if search_term and search_term.strip():
            node_conditions.append("n.name CONTAINS $term")
            query_params['term'] = search_term
        
        # 组装主查询 - 获取符合条件的节点
        main_node_query = "MATCH (n" + entity_label + ")"
        if node_conditions:
            main_node_query += " WHERE " + " AND ".join(node_conditions)
        main_node_query += " RETURN id(n) as id, n.name as name, labels(n) as labels LIMIT 200"
        
        # 执行主节点查询
        main_nodes_result = graph_db.run(main_node_query, **query_params).data()
        
        if not main_nodes_result:
            return jsonify({
                'success': True,
                'message': '没有找到符合条件的节点',
                'nodes': [],
                'links': []
            })
        
        # 获取主节点ID
        main_node_ids = [node['id'] for node in main_nodes_result]
        main_node_ids_param = ','.join([str(id) for id in main_node_ids])
        
        # 构建出发关系查询
        outgoing_query = f"""
        MATCH (source)-[r]->(target)
        WHERE id(source) IN [{main_node_ids_param}]
        """
        if relation_type and relation_type != 'all':
            outgoing_query += f" AND type(r) = '{relation_type}'"
        outgoing_query += """
        RETURN id(source) as source, id(target) as target, type(r) as type,
               labels(source) as source_labels, labels(target) as target_labels,
               source.name as source_name, target.name as target_name
        """
        
        # 执行出发关系查询
        outgoing_rels = graph_db.run(outgoing_query).data()
        
        # 构建到达关系查询
        incoming_query = f"""
        MATCH (source)-[r]->(target)
        WHERE id(target) IN [{main_node_ids_param}]
        """
        if relation_type and relation_type != 'all':
            incoming_query += f" AND type(r) = '{relation_type}'"
        incoming_query += """
        RETURN id(source) as source, id(target) as target, type(r) as type,
               labels(source) as source_labels, labels(target) as target_labels,
               source.name as source_name, target.name as target_name
        LIMIT 1000
        """
        
        # 执行到达关系查询
        incoming_rels = graph_db.run(incoming_query).data()
        
        # 合并所有关系
        relationships_result = outgoing_rels + incoming_rels
        
        # 构建节点映射
        nodes_map = {}
        
        # 首先添加主要节点（即使它们没有关系）
        for node in main_nodes_result:
            node_type = node['labels'][0] if node['labels'] else "Unknown"
            nodes_map[node['id']] = {
                'id': str(node['id']),
                'name': node['name'],
                'category': node_type,
                'symbolSize': 40 if node_type == 'Disease' else 30
            }
        
        # 再添加关系中涉及的所有节点
        for rel in relationships_result:
            if rel['source'] not in nodes_map:
                source_type = rel['source_labels'][0] if rel['source_labels'] else "Unknown"
                nodes_map[rel['source']] = {
                    'id': str(rel['source']),
                    'name': rel['source_name'],
                    'category': source_type,
                    'symbolSize': 40 if source_type == 'Disease' else 30
                }
            
            if rel['target'] not in nodes_map:
                target_type = rel['target_labels'][0] if rel['target_labels'] else "Unknown"
                nodes_map[rel['target']] = {
                    'id': str(rel['target']),
                    'name': rel['target_name'],
                    'category': target_type,
                    'symbolSize': 40 if target_type == 'Disease' else 30
                }
        
        # 构建返回的节点和关系列表
        nodes = list(nodes_map.values())
        links = []
        for rel in relationships_result:
            links.append({
                'source': str(rel['source']),
                'target': str(rel['target']),
                'name': rel['type']
            })
        
        return jsonify({
            'success': True,
            'nodes': nodes,
            'links': links
        })
    except Exception as e:
        print(f"筛选图谱数据失败: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'筛选图谱数据失败: {str(e)}',
            'nodes': [],
            'links': []
        })

@graph_api.route('/search', methods=['GET'])
def search_entity():
    """
    搜索实体

    请求参数:
        term: 搜索关键词

    返回:
        包含搜索关键词的实体和相关关系
    """
    try:
        # 确保数据库已连接
        if not initialize_graph_db():
            return jsonify({
                'success': False,
                'message': '数据库连接失败',
                'nodes': [],
                'links': []
            })

        # 获取搜索关键词
        term = request.args.get('term', '')

        if not term:
            return jsonify({
                'success': False,
                'message': '搜索关键词不能为空',
                'nodes': [],
                'links': []
            })

        # 搜索包含关键词的节点
        query_nodes = """
        MATCH (n)
        WHERE n.name CONTAINS $term
        RETURN id(n) as id, labels(n) as labels, n.name as name
        LIMIT 100
        """
        search_nodes_result = graph_db.run(query_nodes, term=term).data()

        if not search_nodes_result:
            return jsonify({
                'success': True,
                'message': '没有找到匹配的实体',
                'nodes': [],
                'links': []
            })

        # 获取节点ID列表
        search_node_ids = [node['id'] for node in search_nodes_result]
        node_ids_param = ','.join([str(id) for id in search_node_ids])

        # 查询这些节点的出发关系及目标节点
        outgoing_query = f"""
        MATCH (source)-[r]->(target)
        WHERE id(source) IN [{node_ids_param}]
        RETURN id(source) as source, id(target) as target, type(r) as type,
               labels(source) as source_labels, labels(target) as target_labels,
               source.name as source_name, target.name as target_name
        LIMIT 500
        """
        outgoing_rels = graph_db.run(outgoing_query).data()
        
        # 查询这些节点的到达关系及源节点
        incoming_query = f"""
        MATCH (source)-[r]->(target)
        WHERE id(target) IN [{node_ids_param}]
        RETURN id(source) as source, id(target) as target, type(r) as type,
               labels(source) as source_labels, labels(target) as target_labels,
               source.name as source_name, target.name as target_name
        LIMIT 500
        """
        incoming_rels = graph_db.run(incoming_query).data()
        
        # 合并所有关系
        relationships_result = outgoing_rels + incoming_rels
        
        # 构建节点映射
        nodes_map = {}
        
        # 首先添加搜索结果节点
        for node in search_nodes_result:
            node_type = node['labels'][0] if node['labels'] else "Unknown"
            nodes_map[node['id']] = {
                'id': str(node['id']),
                'name': node['name'],
                'category': node_type,
                'symbolSize': 45 if node_type == 'Disease' else 35  # 略微放大搜索结果节点
            }
        
        # 添加关系中涉及的所有节点
        for rel in relationships_result:
            if rel['source'] not in nodes_map:
                source_type = rel['source_labels'][0] if rel['source_labels'] else "Unknown"
                nodes_map[rel['source']] = {
                    'id': str(rel['source']),
                    'name': rel['source_name'],
                    'category': source_type,
                    'symbolSize': 40 if source_type == 'Disease' else 30
                }
            
            if rel['target'] not in nodes_map:
                target_type = rel['target_labels'][0] if rel['target_labels'] else "Unknown"
                nodes_map[rel['target']] = {
                    'id': str(rel['target']),
                    'name': rel['target_name'],
                    'category': target_type,
                    'symbolSize': 40 if target_type == 'Disease' else 30
                }
        
        # 构建返回的节点和关系列表
        nodes = list(nodes_map.values())
        links = []
        
        # 添加所有关系到返回列表
        for rel in relationships_result:
            links.append({
                'source': str(rel['source']),
                'target': str(rel['target']),
                'name': rel['type']
            })

        return jsonify({
            'success': True,
            'nodes': nodes,
            'links': links
        })
    except Exception as e:
        print(f"搜索实体失败: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'搜索实体失败: {str(e)}',
            'nodes': [],
            'links': []
        })

@graph_api.route('/add_node', methods=['POST'])
def add_node():
    """
    添加节点

    请求参数:
        type: 节点类型
        name: 节点名称

    返回:
        添加结果
    """
    try:
        # 确保数据库已连接
        if not initialize_graph_db():
            return jsonify({
                'success': False,
                'message': '数据库连接失败'
            })

        # 获取节点信息
        data = request.get_json()
        node_type = data.get('type')
        node_name = data.get('name')

        # 验证必要字段
        if not node_type or not node_name:
            return jsonify({
                'success': False,
                'message': '节点类型和名称不能为空'
            })

        # 检查节点是否已存在
        query_check = f"""
        MATCH (n:{node_type} {{name: $name}})
        RETURN count(n) as count
        """
        result = graph_db.run(query_check, name=node_name).data()

        if result[0]['count'] > 0:
            return jsonify({
                'success': False,
                'message': f'节点 {node_name} 已存在'
            })

        # 创建节点
        node = Node(node_type, name=node_name)
        graph_db.create(node)

        return jsonify({
            'success': True,
            'message': f'节点 {node_name} 添加成功',
            'id': str(node.identity)
        })
    except Exception as e:
        print(f"添加节点失败: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'添加节点失败: {str(e)}'
        })

@graph_api.route('/add_relation', methods=['POST'])
def add_relation():
    """
    添加关系

    请求参数:
        source: 源节点名称
        type: 关系类型
        target: 目标节点名称

    返回:
        添加结果
    """
    try:
        # 确保数据库已连接
        if not initialize_graph_db():
            return jsonify({
                'success': False,
                'message': '数据库连接失败'
            })

        # 获取关系信息
        data = request.get_json()
        source_name = data.get('source')
        relation_type = data.get('type')
        target_name = data.get('target')

        # 验证必要字段
        if not source_name or not relation_type or not target_name:
            return jsonify({
                'success': False,
                'message': '源节点、关系类型和目标节点不能为空'
            })

        # 查找源节点和目标节点
        query_source = """
        MATCH (source)
        WHERE source.name = $name
        RETURN source, labels(source) as labels
        LIMIT 1
        """
        source_result = graph_db.run(query_source, name=source_name).data()

        query_target = """
        MATCH (target)
        WHERE target.name = $name
        RETURN target, labels(target) as labels
        LIMIT 1
        """
        target_result = graph_db.run(query_target, name=target_name).data()

        # 检查节点是否存在
        if not source_result:
            return jsonify({
                'success': False,
                'message': f'源节点 {source_name} 不存在'
            })

        if not target_result:
            return jsonify({
                'success': False,
                'message': f'目标节点 {target_name} 不存在'
            })
            
        # 获取节点类型
        source_type = source_result[0]['labels'][0] if source_result[0]['labels'] else None
        target_type = target_result[0]['labels'][0] if target_result[0]['labels'] else None

        # 检查关系约束
        relation_constraints = {
            'has_symptom': {'source': 'Disease', 'target': 'Symptom'},
            'belongs_to': [
                {'source': 'Disease', 'target': 'Department'},
                {'source': 'Department', 'target': 'Department'}
            ],
            'common_drug': {'source': 'Disease', 'target': 'Drug'},
            'recommand_drug': {'source': 'Disease', 'target': 'Drug'},
            'do_eat': {'source': 'Disease', 'target': 'Food'},
            'no_eat': {'source': 'Disease', 'target': 'Food'},
            'recommand_eat': {'source': 'Disease', 'target': 'Food'},
            'need_check': {'source': 'Disease', 'target': 'Check'},
            'acompany_with': {'source': 'Disease', 'target': 'Disease'},
            'drugs_of': {'source': 'Producer', 'target': 'Drug'}
        }

        # 验证关系类型和节点类型是否匹配
        valid_relation = False
        if relation_type in relation_constraints:
            constraints = relation_constraints[relation_type]
            if isinstance(constraints, list):
                # 处理多种可能的约束组合
                for constraint in constraints:
                    if source_type == constraint['source'] and target_type == constraint['target']:
                        valid_relation = True
                        break
            else:
                # 单一约束
                if source_type == constraints['source'] and target_type == constraints['target']:
                    valid_relation = True

        if not valid_relation:
            relation_description = {
                'has_symptom': '疾病->症状',
                'belongs_to': '疾病->科室 或 科室->科室',
                'common_drug': '疾病->药品',
                'recommand_drug': '疾病->药品',
                'do_eat': '疾病->食物',
                'no_eat': '疾病->食物',
                'recommand_eat': '疾病->食物',
                'need_check': '疾病->检查',
                'acompany_with': '疾病->疾病',
                'drugs_of': '药品大类->药品'
            }
            return jsonify({
                'success': False,
                'message': f'关系类型 {relation_type} 不适用于 {source_type}->{target_type} 节点, 应为 {relation_description.get(relation_type, "未知")}'
            })

        # 检查关系是否已存在
        query_check = f"""
        MATCH (source)-[r:{relation_type}]->(target)
        WHERE source.name = $source_name AND target.name = $target_name
        RETURN count(r) as count
        """
        check_result = graph_db.run(
            query_check,
            source_name=source_name,
            target_name=target_name
        ).data()

        if check_result[0]['count'] > 0:
            return jsonify({
                'success': False,
                'message': f'关系 {source_name}-[{relation_type}]->{target_name} 已存在'
            })

        # 创建关系
        query_create = f"""
        MATCH (source), (target)
        WHERE source.name = $source_name AND target.name = $target_name
        CREATE (source)-[r:{relation_type}]->(target)
        RETURN r
        """
        graph_db.run(
            query_create,
            source_name=source_name,
            target_name=target_name
        )

        return jsonify({
            'success': True,
            'message': f'关系 {source_name}-[{relation_type}]->{target_name} 添加成功'
        })
    except Exception as e:
        print(f"添加关系失败: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'添加关系失败: {str(e)}'
        })

@graph_api.route('/delete_node', methods=['POST'])
def delete_node():
    """
    删除节点

    请求参数:
        id: 节点ID

    返回:
        删除结果
    """
    try:
        # 确保数据库已连接
        if not initialize_graph_db():
            return jsonify({
                'success': False,
                'message': '数据库连接失败'
            })

        # 获取节点ID
        data = request.get_json()
        node_id = data.get('id')

        # 验证必要字段
        if not node_id:
            return jsonify({
                'success': False,
                'message': '节点ID不能为空'
            })

        # 查找节点
        query_node = """
        MATCH (n)
        WHERE id(n) = $id
        RETURN n.name as name
        """
        node_result = graph_db.run(query_node, id=int(node_id)).data()

        if not node_result:
            return jsonify({
                'success': False,
                'message': f'节点ID {node_id} 不存在'
            })

        node_name = node_result[0]['name']

        # 删除节点及其关系
        query_delete = """
        MATCH (n)
        WHERE id(n) = $id
        DETACH DELETE n
        """
        graph_db.run(query_delete, id=int(node_id))

        return jsonify({
            'success': True,
            'message': f'节点 {node_name} 及其关系已删除'
        })
    except Exception as e:
        print(f"删除节点失败: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'删除节点失败: {str(e)}'
        })

@graph_api.route('/node_detail', methods=['GET'])
def get_node_detail():
    """
    获取节点详情，包括所有属性和关联关系
    """
    try:
        # 建立数据库连接
        if not initialize_graph_db():
            return jsonify({"success": False, "message": "无法连接到数据库"})
        
        # 获取节点ID
        node_id = request.args.get('id')
        if not node_id:
            return jsonify({"success": False, "message": "未提供节点ID"})
        
        # 获取节点属性
        node_query = "MATCH (n) WHERE ID(n) = $node_id RETURN n, labels(n) as labels"
        node_result = graph_db.run(node_query, node_id=int(node_id)).data()
        
        if not node_result:
            return jsonify({"success": False, "message": "未找到对应节点"})
        
        node = node_result[0]['n']
        labels = node_result[0]['labels']
        
        # 获取出发关系
        outgoing_query = """
        MATCH (n)-[r]->(m) 
        WHERE ID(n) = $node_id 
        RETURN type(r) as type, ID(r) as rel_id, ID(m) as target_id, 
               m.name as target_name, labels(m) as target_labels
        """
        outgoing_relations = graph_db.run(outgoing_query, node_id=int(node_id)).data()
        
        # 获取到达关系
        incoming_query = """
        MATCH (m)-[r]->(n) 
        WHERE ID(n) = $node_id 
        RETURN type(r) as type, ID(r) as rel_id, ID(m) as source_id, 
               m.name as source_name, labels(m) as source_labels
        """
        incoming_relations = graph_db.run(incoming_query, node_id=int(node_id)).data()
        
        # 处理关系数据
        relationships = []
        
        # 关系类型名称映射
        relation_type_map = {
            'has_symptom': '症状',
            'belongs_to': '所属',
            'common_drug': '常用药物',
            'recommand_drug': '推荐药物',
            'do_eat': '宜吃',
            'no_eat': '忌吃',
            'recommand_eat': '推荐食物',
            'need_check': '需检查',
            'acompany_with': '并发症',
            'drugs_of': '生产药品'
        }
        
        # 添加出发关系
        for rel in outgoing_relations:
            relationships.append({
                'direction': 'outgoing',
                'type': rel['type'],
                'type_name': relation_type_map.get(rel['type'], rel['type']),
                'rel_id': rel['rel_id'],
                'target_id': rel['target_id'],
                'target_name': rel['target_name'],
                'target_label': rel['target_labels'][0] if rel['target_labels'] else ''
            })
        
        # 添加到达关系
        for rel in incoming_relations:
            relationships.append({
                'direction': 'incoming',
                'type': rel['type'],
                'type_name': relation_type_map.get(rel['type'], rel['type']),
                'rel_id': rel['rel_id'],
                'source_id': rel['source_id'],
                'source_name': rel['source_name'],
                'source_label': rel['source_labels'][0] if rel['source_labels'] else ''
            })
        
        # 返回节点详情
        return jsonify({
            "success": True,
            "properties": dict(node),
            "labels": labels,
            "relationships": relationships
        })
        
    except Exception as e:
        return jsonify({"success": False, "message": f"获取节点详情时出错: {str(e)}"})

