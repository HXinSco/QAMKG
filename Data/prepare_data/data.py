import requests
from bs4 import BeautifulSoup

# 目标URL
url = "http://www.adds.org.cn/knowledge"

# 发送HTTP请求
response = requests.get(url)

# 检查请求是否成功
if response.status_code == 200:
    # 解析HTML内容
    soup = BeautifulSoup(response.text, 'html.parser')

    # 查找“知识”相关的信息
    # 这里假设“知识”信息在一个特定的HTML标签中，例如<div class="knowledge-content">
    knowledge_content = soup.find('div', class_='knowledge-content')

    if knowledge_content:
        # 提取每个知识条目的信息
        knowledge_items = knowledge_content.find_all('div', class_='knowledge-item')

        for item in knowledge_items:
            # 假设每个知识条目信息在一个<div class="knowledge-item">标签中
            title = item.find('h2').text.strip()
            description = item.find('p').text.strip()
            print(f"标题: {title}")
            print(f"描述: {description}")
            print("-" * 40)
    else:
        print("未找到“知识”相关的信息")
else:
    print(f"请求失败，状态码: {response.status_code}")