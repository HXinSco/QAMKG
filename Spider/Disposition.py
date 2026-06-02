import os
import sys
import subprocess
import platform
import time
import requests
import zipfile
import shutil

# 定义常量 - 修改为用户已下载的Neo4j版本和路径
NEO4J_VERSION = "5.21.2"  # 修改为用户已下载的Neo4j版本
NEO4J_URL = f"https://neo4j.com/artifact.php?name=neo4j-community-{NEO4J_VERSION}-windows.zip"
NEO4J_URL_FALLBACK = f"https://dist.neo4j.org/neo4j-community-{NEO4J_VERSION}-windows.zip"
# 修改为用户实际存放的路径
NEO4J_DEFAULT_PATH = r"D:\neo4j-community-5.21.2"
NEO4J_USERNAME = "neo4j"
NEO4J_PASSWORD = "hx201816"  # 默认密码，之后会修改

# 代理配置，如果需要
PROXIES = {
    'http': 'http://127.0.0.1:7890',
    'https': 'http://127.0.0.1:7890'
}

def set_proxy():
    """设置代理"""
    try:
        # 设置环境变量代理
        os.environ['HTTP_PROXY'] = PROXIES['http']
        os.environ['HTTPS_PROXY'] = PROXIES['https']
        
        # 设置requests代理
        session = requests.Session()
        session.proxies = PROXIES
        return session
    except Exception as e:
        print(f"设置代理时发生错误: {e}")
        return requests.Session()

def create_session_with_retry():
    """创建带有重试机制的会话"""
    session = set_proxy()  # 使用代理会话
    retry = requests.adapters.Retry(
        total=5,
        backoff_factor=1,
        status_forcelist=[500, 502, 503, 504]
    )
    adapter = requests.adapters.HTTPAdapter(max_retries=retry)
    session.mount('http://', adapter)
    session.mount('https://', adapter)
    return session

def download_file(url, filename, timeout=60, max_retries=3, use_proxy=False):
    """下载文件的通用函数，带有重试机制"""
    session = create_session_with_retry() if use_proxy else requests.Session()
    
    for attempt in range(max_retries):
        try:
            print(f"正在下载 {filename}... (尝试 {attempt + 1}/{max_retries})")
            response = session.get(url, timeout=timeout, stream=True)
            total_size = int(response.headers.get('content-length', 0))
            
            if response.status_code == 200:
                with open(filename, 'wb') as f:
                    if total_size > 0:
                        downloaded = 0
                        for chunk in response.iter_content(chunk_size=1024*1024):  # 1MB chunks
                            f.write(chunk)
                            downloaded += len(chunk)
                            percent = int(100 * downloaded / total_size)
                            sys.stdout.write(f"\r下载进度: {percent}% ({downloaded} / {total_size} 字节)")
                            sys.stdout.flush()
                    else:
                        f.write(response.content)
                
                print(f"\n{filename} 下载成功！")
                return True
            else:
                print(f"下载失败，HTTP状态码: {response.status_code}")
                
        except Exception as e:
            print(f"下载过程中发生错误: {e}")
            if attempt < max_retries - 1:
                wait_time = (attempt + 1) * 2
                print(f"等待 {wait_time} 秒后重试...")
                time.sleep(wait_time)
            continue
            
    return False

def check_java():
    """检查Java是否已安装"""
    try:
        result = subprocess.run(['java', '-version'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode == 0:
            print("Java已安装")
            return True
        else:
            print("未检测到Java")
            return False
    except:
        print("未检测到Java")
        return False

def install_java():
    """安装Java环境"""
    print("请按照以下步骤安装Java环境:")
    print("1. 从以下地址下载Java 8:")
    print("   https://www.oracle.com/java/technologies/javase/javase8-archive-downloads.html")
    print("   或者")
    print("   https://repo.huaweicloud.com/java/jdk/8u202-b08/jdk-8u202-windows-x64.exe (华为镜像)")
    print("2. 运行安装程序，使用默认安装路径")
    print("3. 设置环境变量JAVA_HOME指向JDK安装目录，并将%JAVA_HOME%\\bin添加到PATH中")
    print("4. 重新运行此脚本并继续安装")
    return False

def install_python_packages():
    """安装必要的Python包"""
    try:
        # 使用清华镜像源
        pip_index_url = "https://pypi.tuna.tsinghua.edu.cn/simple/"
        
        # 更新pip
        print("正在更新pip...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "pip", 
                              "-i", pip_index_url])
        
        # 安装必要的包，使用可用的py2neo版本
        packages = [
            "py2neo",  # 不再指定版本，使用当前可用版本
            "numpy", 
            "pandas", 
            "scikit-learn", 
            "nltk", 
            "flask", 
            "flask-cors", 
            "pymysql", 
            "networkx", 
            "matplotlib",
            "jieba",
            "requests",
            "findspark"
        ]
        
        print("正在安装Python包...")
        for package in packages:
            print(f"安装 {package}")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", package, 
                                      "-i", pip_index_url])
                print(f"{package} 安装成功")
            except Exception as e:
                print(f"{package} 安装失败: {e}")
                if "py2neo" in package:  # py2neo是核心依赖，必须安装成功
                    print("尝试安装最新版本的py2neo...")
                    try:
                        # 尝试明确安装2021版本
                        subprocess.check_call([sys.executable, "-m", "pip", "install", "py2neo==2021.2.4", 
                                              "-i", pip_index_url])
                        print("py2neo 2021.2.4 安装成功")
                    except Exception as e2:
                        print(f"备选方案也失败: {e2}")
                        raise
        
        # 下载NLTK数据
        print("下载NLTK数据...")
        try:
            import nltk
            nltk.download('punkt')
            nltk.download('stopwords')
            nltk.download('wordnet')
        except Exception as e:
            print(f"下载NLTK数据时发生错误: {e}")
        
        print("Python包安装完成！")
        return True
    except Exception as e:
        print(f"安装Python包时发生错误: {e}")
        return False

def check_neo4j_installed():
    """检查Neo4j是否已安装"""
    if os.path.exists(NEO4J_DEFAULT_PATH) and os.path.exists(os.path.join(NEO4J_DEFAULT_PATH, "bin", "neo4j.bat")):
        print(f"检测到Neo4j安装在 {NEO4J_DEFAULT_PATH}")
        return True
    return False

def install_neo4j():
    """安装Neo4j"""
    if check_neo4j_installed():
        print("Neo4j已安装，跳过安装步骤")
        return True
    
    print(f"在 {NEO4J_DEFAULT_PATH} 未找到Neo4j，请检查路径是否正确")
    print("如果您确定Neo4j已安装在其他位置，请修改此脚本中的NEO4J_DEFAULT_PATH变量")
    return False

def configure_neo4j():
    """配置Neo4j数据库 - 适用于Neo4j 3.5.9"""
    try:
        # 修改配置文件 - Neo4j 3.5.9配置文件路径
        conf_file = os.path.join(NEO4J_DEFAULT_PATH, "conf", "neo4j.conf")
        if not os.path.exists(conf_file):
            print(f"错误：找不到Neo4j配置文件 {conf_file}")
            return False
        
        with open(conf_file, 'r') as f:
            conf_content = f.read()
        
        # 修改配置 - 使用Neo4j 3.5.9兼容的配置格式
        new_conf = conf_content
        
        # Neo4j 3.5.x使用的是dbms.connectors.default_listen_address
        if "#dbms.connectors.default_listen_address=0.0.0.0" in new_conf:
            new_conf = new_conf.replace("#dbms.connectors.default_listen_address=0.0.0.0", 
                                       "dbms.connectors.default_listen_address=0.0.0.0")
        
        # 如果没有，添加额外配置
        extra_configs = [
            "dbms.security.auth_enabled=true",
            "dbms.memory.heap.initial_size=512m",
            "dbms.memory.heap.max_size=1G"
        ]
        
        for config in extra_configs:
            if config not in new_conf:
                new_conf += f"\n{config}"
        
        # 写回配置文件
        with open(conf_file, 'w') as f:
            f.write(new_conf)
        
        print("Neo4j配置更新完成")
        return True
        
    except Exception as e:
        print(f"配置Neo4j时发生错误: {e}")
        return False

def start_neo4j():
    """启动Neo4j服务 - 适用于Neo4j 3.5.9"""
    try:
        neo4j_bat = os.path.join(NEO4J_DEFAULT_PATH, "bin", "neo4j.bat")
        
        # 停止可能已经运行的服务
        print("正在停止可能运行的Neo4j服务...")
        subprocess.run([neo4j_bat, "stop"], shell=True)
        time.sleep(2)
        
        # 启动服务
        print("正在启动Neo4j服务...")
        # 使用subprocess.Popen启动服务，并保持终端窗口打开
        subprocess.Popen([neo4j_bat, "console"], shell=True, creationflags=subprocess.CREATE_NEW_CONSOLE)
        
        # 等待服务启动
        print("等待Neo4j服务启动...")
        time.sleep(15)  # 增加等待时间，确保服务完全启动
        print("Neo4j服务应已启动")
        
        print("\n首次使用Neo4j时：")
        print(f"1. 访问 http://localhost:7474 登录Neo4j浏览器")
        print(f"2. 默认用户名: {NEO4J_USERNAME}, 默认密码: neo4j")
        print(f"3. 首次登录时，系统会要求修改密码，建议修改为: {NEO4J_PASSWORD}")
        
        return True
        
    except Exception as e:
        print(f"启动Neo4j服务时发生错误: {e}")
        return False

def check_neo4j_connection():
    """测试Neo4j连接 - 适用于Neo4j 3.5.9，兼容py2neo 2021.2.4版本"""
    try:
        import py2neo
        
        # 获取已安装的py2neo版本
        py2neo_version = py2neo.__version__
        print(f"已安装的py2neo版本: {py2neo_version}")
        
        # 尝试连接Neo4j
        print("尝试连接Neo4j数据库...")
        try:
            # 使用py2neo 2021.x版本的连接方式
            graph = py2neo.Graph("bolt://localhost:7687", auth=(NEO4J_USERNAME, NEO4J_PASSWORD))
            print("使用py2neo 2021.x连接方式成功")
        except Exception as e1:
            print(f"使用py2neo 2021.x连接方式失败: {e1}")
            try:
                # 尝试使用其他连接方式
                graph = py2neo.Graph(host="localhost", port=7687, 
                                     user=NEO4J_USERNAME, password=NEO4J_PASSWORD)
                print("使用py2neo旧版连接方式成功")
            except Exception as e2:
                print(f"使用旧版连接方式也失败: {e2}")
                print("请确保Neo4j服务已启动，并且密码设置正确")
                raise
        
        # 执行简单查询测试连接
        result = graph.run("RETURN 'Neo4j连接成功' AS message").data()
        print(f"Neo4j数据库连接测试: {result[0]['message']}")
        
        # 保存连接信息到文件，供其他脚本使用
        with open("neo4j_connection.py", "w") as f:
            f.write(f"""# Neo4j连接配置
NEO4J_URI = "bolt://localhost:7687"
NEO4J_USERNAME = "{NEO4J_USERNAME}"
NEO4J_PASSWORD = "{NEO4J_PASSWORD}"
NEO4J_VERSION = "{NEO4J_VERSION}"

# 使用以下代码连接到Neo4j (兼容py2neo 2021.2.4及以上版本)
# from py2neo import Graph
# graph = Graph(NEO4J_URI, auth=(NEO4J_USERNAME, NEO4J_PASSWORD))
""")
        print("连接配置已保存到neo4j_connection.py文件")
        
        return True
    except Exception as e:
        print(f"Neo4j连接测试失败: {e}")
        print("请确保Neo4j服务已启动，并且密码设置正确。")
        return False

def main():
    """主函数"""
    print("=" * 50)
    print("知识图谱环境配置")
    print("=" * 50)

    # 检查操作系统
    if platform.system() != "Windows":
        print("警告：此脚本主要为Windows系统设计，在其他系统上可能会有兼容性问题")

    # 检查Java环境
    print("\n1. 检查Java环境...")
    if not check_java():
        if not install_java():
            print("请安装Java后重新运行此脚本")
            return

    # 安装Python包
    print("\n2. 安装Python包...")
    if not install_python_packages():
        print("安装Python包失败，请解决上述错误后重新运行")
        return

    # 检查已安装的Neo4j
    print("\n3. 检查Neo4j安装...")
    if not check_neo4j_installed():
        print(f"在指定路径 {NEO4J_DEFAULT_PATH} 下未找到Neo4j安装")
        print("请确认您的Neo4j安装路径，并在脚本中更新NEO4J_DEFAULT_PATH变量")
        return

    # 配置Neo4j
    print("\n4. 配置Neo4j...")
    if not configure_neo4j():
        print("配置Neo4j失败，请解决上述错误后重新运行")
        return

    # 启动Neo4j
    print("\n5. 启动Neo4j服务...")
    if not start_neo4j():
        print("启动Neo4j服务失败，请解决上述错误后重新运行")
        return

    # 测试Neo4j连接
    print("\n6. 测试Neo4j连接...")
    check_neo4j_connection()
    
    print("\n=" * 50)
    print("知识图谱环境配置完成！")
    print("=" * 50)
    print("\n重要说明:")
    print(f"1. Neo4j 3.5.9 已配置，服务应该已在 {NEO4J_DEFAULT_PATH} 启动")
    print("2. 请确保您能通过 http://localhost:7474 访问Neo4j浏览器")
    print("3. 初次使用时，需要将默认密码从'neo4j'修改为'123456'")
    print("4. 如果连接测试失败，请尝试手动启动Neo4j服务:")
    print(f"   cd {NEO4J_DEFAULT_PATH}\\bin")
    print("   neo4j.bat console")
    print("5. 您可以使用neo4j_connection.py中的配置连接到Neo4j")

if __name__ == "__main__":
    main()
