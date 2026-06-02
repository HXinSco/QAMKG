#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
知识图谱创建脚本
功能：
1. 清空现有知识图谱
2. 调用构建医疗知识图谱的代码重新创建图谱
"""

import os
import sys
from py2neo import Graph
import time

# 获取项目根目录并添加到系统路径
current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(current_dir)
sys.path.append(root_dir)

# 连接Neo4j数据库
def connect_neo4j():
    try:
        graph = Graph("bolt://localhost:7687", auth=("neo4j", "hx201816"))
        print("成功连接到Neo4j数据库！")
        return graph
    except Exception as e:
        print(f"连接Neo4j数据库失败: {str(e)}")
        return None

# 清空知识图谱
def clear_graph(graph):
    try:
        print("开始清空知识图谱...")
        # 先删除所有关系
        graph.run("MATCH ()-[r]-() DELETE r")
        print("所有关系已删除")
        
        # 再删除所有节点
        graph.run("MATCH (n) DELETE n")
        print("所有节点已删除")
        
        # 验证是否完全清空
        result = graph.run("MATCH (n) RETURN count(n) AS count").data()
        if result[0]['count'] == 0:
            print("知识图谱已完全清空！")
            return True
        else:
            print(f"警告：图谱中仍有 {result[0]['count']} 个节点未删除!")
            return False
    except Exception as e:
        print(f"清空知识图谱失败: {str(e)}")
        return False

# 导入构建医疗图谱的模块并执行
def build_medical_graph():
    try:
        # 导入build_medicalgraph模块
        print("正在导入build_medicalgraph模块...")
        from Data.build_medicalgraph import MedicalGraph
        
        # 创建医疗图谱对象并开始构建
        print("开始构建医疗知识图谱...")
        medical_graph = MedicalGraph()
        
        # 创建节点
        print("第一步：创建图谱节点...")
        medical_graph.create_graphnodes()
        
        # 创建关系
        print("第二步：创建图谱关系...")
        medical_graph.create_graphrels()
        
        print("医疗知识图谱构建完成！")
        return True
    except Exception as e:
        print(f"构建医疗知识图谱失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("=== 开始知识图谱重建过程 ===")
    start_time = time.time()
    
    # 连接数据库
    graph = connect_neo4j()
    if not graph:
        print("无法继续，程序退出。")
        sys.exit(1)
    
    # 清空图谱
    if not clear_graph(graph):
        print("清空图谱失败，程序退出。")
        sys.exit(1)
    
    # 重建图谱
    if not build_medical_graph():
        print("重建图谱失败，程序退出。")
        sys.exit(1)
    
    end_time = time.time()
    print(f"=== 知识图谱重建完成！用时 {end_time - start_time:.2f} 秒 ===")
