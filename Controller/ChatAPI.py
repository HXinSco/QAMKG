#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import sys
import traceback

# 获取项目根目录并添加到系统路径
current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(current_dir)
sys.path.append(root_dir)

from flask import Blueprint, request, jsonify
# 导入真实的ChatBotGraph类
from Data.chatbot_graph import ChatBotGraph

# 创建聊天机器人蓝图
chat_api = Blueprint('chat_api', __name__)

# 全局聊天机器人实例
chatbot = None

def initialize_chatbot():
    """
    初始化聊天机器人
    """
    global chatbot
    if chatbot is None:
        print("正在初始化聊天机器人...")
        try:
            chatbot = ChatBotGraph()
            print("聊天机器人初始化成功")
            return True
        except Exception as e:
            print(f"聊天机器人初始化失败: {str(e)}")
            traceback.print_exc()
            return False
    return True


@chat_api.route('/bot', methods=['POST'])
def chat_with_bot():
    """
    与聊天机器人交互API

    请求参数:
        question: 用户提问

    返回:
        聊天机器人的回答
    """
    try:
        # 确保聊天机器人已初始化
        if not initialize_chatbot():
            return jsonify({
                'success': False,
                'message': '聊天机器人初始化失败',
                'answer': '系统暂时无法回答您的问题，请稍后再试。'
            })

        # 获取用户问题
        data = request.get_json()
        if not data:
            return jsonify({
                'success': False,
                'message': '无效的请求数据',
                'answer': '请提供有效的问题。'
            })
            
        question = data.get('question', '').strip()

        # 验证问题非空
        if not question:
            return jsonify({
                'success': False,
                'message': '问题不能为空',
                'answer': '请输入您的问题。'
            })

        # 获取聊天机器人回答
        print(f"收到用户问题: {question}")
        answer = chatbot.chat_main(question)
        print(f"机器人回答: {answer}")

        # 返回结果
        return jsonify({
            'success': True,
            'message': '回答成功',
            'answer': answer
        })
    except Exception as e:
        error_msg = f"回答失败: {str(e)}"
        print(error_msg)
        traceback.print_exc()
        return jsonify({
            'success': False,
            'message': error_msg,
            'answer': '系统出现错误，无法回答您的问题。请稍后再试。'
        })


@chat_api.route('/info', methods=['GET'])
def get_info():
    """
    获取聊天机器人信息

    返回:
        聊天机器人的状态信息
    """
    # 检查聊天机器人是否已初始化
    is_initialized = chatbot is not None

    return jsonify({
        'success': True,
        'status': 'active' if is_initialized else 'inactive',
        'message': '聊天机器人已初始化' if is_initialized else '聊天机器人未初始化'
    })