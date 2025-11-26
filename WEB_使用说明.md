# OKX 流动性池监控 - Web 版本使用说明

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 启动服务器

**Windows:**
```bash
start_server.bat
```

**Linux/Mac:**
```bash
python app.py
```

### 3. 访问网页

在浏览器中打开：`http://localhost:5000`

## 功能说明

### 查询历史

1. 选择网络（Base/BSC/Ethereum）
2. 输入代币合约地址（0x开头）
3. 点击"查询历史"按钮
4. 查看历史流动性变更记录

### 实时监控

1. 选择网络
2. 输入代币合约地址
3. 设置轮询间隔（建议3-10秒）
4. 点击"开始监控"按钮
5. 新记录会自动显示在列表顶部，并高亮显示
6. 点击"停止监控"按钮停止监控

## 代码结构说明

### 优化后的代码结构

1. **liquidity_service.py** - 核心业务逻辑模块
   - 配置管理（只支持 base、bsc、eth）
   - 工具函数（Web3交互、交易解析等）
   - OKX API 封装
   - 数据处理函数

2. **app.py** - Flask Web API 服务器
   - REST API 接口
   - SSE 实时推送
   - 监控任务管理

3. **templates/index.html** - 前端页面
   - 现代化 UI 设计
   - 实时数据展示
   - SSE 客户端实现

## 主要优化

### 1. 代码模块化

- 将业务逻辑从原始脚本中分离
- 清晰的函数职责划分
- 易于维护和扩展

### 2. 链配置优化

- 只保留 base、bsc、eth 三个链
- 简化配置管理
- 减少不必要的依赖

### 3. Web 化改造

- Flask 后端 API
- 前端 HTML 页面
- SSE 实时推送
- 现代化的 UI 设计

### 4. 实时监控

- 使用 SSE 实现实时推送
- 新记录自动高亮显示
- 支持启动/停止监控
- 可配置轮询间隔

## API 接口

### 查询接口

```
POST /api/query
Body: {
  "chain": "base",
  "token": "0x...",
  "limit": 200
}
```

### 监控接口

```
POST /api/monitor/start
Body: {
  "chain": "base",
  "token": "0x...",
  "interval": 5.0
}

GET /api/monitor/stream/<task_id>
返回: SSE 流式数据
```

## 注意事项

1. **API 限制**: OKX API 可能有频率限制，建议轮询间隔不要太短
2. **网络连接**: 确保服务器能够访问 OKX API 和区块链 RPC 节点
3. **资源消耗**: 实时监控会持续消耗服务器资源
4. **数据准确性**: 只显示成功解析 tokenId 的记录

## 故障排除

### 问题1: 无法启动服务器

**解决**:
- 检查 Python 版本（需要 3.8+）
- 检查依赖是否安装完整
- 检查端口是否被占用

### 问题2: 查询失败

**解决**:
- 检查代币地址格式
- 检查网络是否匹配
- 查看服务器日志

### 问题3: 实时监控不工作

**解决**:
- 检查浏览器是否支持 SSE
- 检查网络连接
- 查看浏览器控制台错误

## 开发说明

### 修改端口

编辑 `app.py`:
```python
port = int(os.environ.get('PORT', 5000))  # 修改这里
```

### 添加新链

1. 在 `liquidity_service.py` 中添加链配置
2. 在前端页面添加网络选项

## 部署

### 本地部署

```bash
python app.py
```

### 生产环境部署

使用 Gunicorn:
```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

## 与原版本的对比

### 原版本 (liquidity_pool_o.py)
- 命令行脚本
- 需要配置参数
- 控制台输出
- 单线程运行

### Web 版本
- Web 界面
- 可视化操作
- 实时监控
- 多用户支持
- 更好的用户体验

## 技术支持

如有问题，请查看：
- `README_WEB.md` - 详细文档
- 服务器日志 - 错误信息
- 浏览器控制台 - 前端错误



