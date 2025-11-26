"""
Flask Web API 服务器
提供流动性池监控的 Web API 接口
"""
from flask import Flask, request, jsonify, render_template, Response
from flask_cors import CORS
import json
import time
import threading
import uuid
from typing import Dict, Set
from web_liquidity_service import (
    fetch_liquidity_history,
    process_liquidity_data,
    CHAIN_ID_MAP,
    CHAIN_DISPLAY_MAP,
)

app = Flask(__name__)
CORS(app)  # 允许跨域请求

# 监控任务管理
monitoring_tasks: Dict[str, Dict] = {}
monitoring_lock = threading.Lock()

# ==================== 工具函数 ====================

def validate_chain(chain: str) -> bool:
    """验证链标识是否有效"""
    return chain.lower() in CHAIN_ID_MAP

def validate_token_address(address: str) -> bool:
    """验证代币地址格式"""
    if not address:
        return False
    if not address.startswith('0x') or len(address) != 42:
        return False
    try:
        int(address, 16)
        return True
    except ValueError:
        return False

# ==================== API 路由 ====================

@app.route('/')
def index():
    """返回前端页面"""
    return render_template('web_index.html')

@app.route('/api/chains', methods=['GET'])
def get_chains():
    """获取支持的链列表"""
    chains = []
    seen_ids = set()
    for slug, chain_id in CHAIN_ID_MAP.items():
        if chain_id in seen_ids:
            continue
        seen_ids.add(chain_id)
        chains.append({
            'slug': slug,
            'chainId': chain_id,
            'name': CHAIN_DISPLAY_MAP.get(slug, slug.title()),
        })
    return jsonify({'success': True, 'chains': chains})

@app.route('/api/query', methods=['POST'])
def query_liquidity():
    """查询流动性变更历史"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': '请求体不能为空'}), 400
        
        chain = data.get('chain', '').lower()
        token = data.get('token', '').strip()
        
        if not chain:
            return jsonify({'success': False, 'error': '链标识不能为空'}), 400
        if not token:
            return jsonify({'success': False, 'error': '代币地址不能为空'}), 400
        
        if not validate_chain(chain):
            return jsonify({'success': False, 'error': f'不支持的链: {chain}'}), 400
        if not validate_token_address(token):
            return jsonify({'success': False, 'error': '代币地址格式不正确'}), 400
        
        limit = int(data.get('limit', 200))
        if limit > 200:
            limit = 200
        if limit < 1:
            limit = 200
        
        # 获取数据
        resp = fetch_liquidity_history(chain, token, limit)
        
        if resp.get('code') != 0:
            return jsonify({
                'success': False,
                'error': f"API返回错误: code={resp.get('code')}, msg={resp.get('msg', '未知错误')}"
            }), 500
        
        change_list = (resp.get('data') or {}).get('changeVOList') or []
        referer = f"https://web3.okx.com/zh-hans/token/{chain}/{token}"
        results = process_liquidity_data(change_list, referer)
        
        return jsonify({
            'success': True,
            'data': results,
            'total': len(results),
            'chain': chain,
            'token': token
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': f'查询失败: {str(e)}'}), 500

@app.route('/api/monitor/start', methods=['POST'])
def start_monitor():
    """启动实时监控"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': '请求体不能为空'}), 400
        
        chain = data.get('chain', '').lower()
        token = data.get('token', '').strip()
        interval = float(data.get('interval', 5.0))
        
        if not chain or not token:
            return jsonify({'success': False, 'error': '链标识和代币地址不能为空'}), 400
        
        if not validate_chain(chain):
            return jsonify({'success': False, 'error': f'不支持的链: {chain}'}), 400
        if not validate_token_address(token):
            return jsonify({'success': False, 'error': '代币地址格式不正确'}), 400
        
        if interval < 1.0:
            interval = 1.0
        if interval > 60.0:
            interval = 60.0
        
        # 生成任务ID
        task_id = str(uuid.uuid4())
        
        # 创建监控任务
        stop_event = threading.Event()
        seen_ids: Set[str] = set()
        
        with monitoring_lock:
            monitoring_tasks[task_id] = {
                'chain': chain,
                'token': token,
                'interval': interval,
                'stop_event': stop_event,
                'seen_ids': seen_ids,
                'thread': None,
            }
        
        return jsonify({
            'success': True,
            'taskId': task_id,
            'message': '监控已启动'
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': f'启动监控失败: {str(e)}'}), 500

@app.route('/api/monitor/stop/<task_id>', methods=['POST'])
def stop_monitor(task_id: str):
    """停止监控"""
    try:
        with monitoring_lock:
            if task_id not in monitoring_tasks:
                return jsonify({'success': False, 'error': '任务不存在'}), 404
            
            task = monitoring_tasks[task_id]
            task['stop_event'].set()
            
            if task['thread'] and task['thread'].is_alive():
                task['thread'].join(timeout=2.0)
            
            del monitoring_tasks[task_id]
        
        return jsonify({'success': True, 'message': '监控已停止'})
        
    except Exception as e:
        return jsonify({'success': False, 'error': f'停止监控失败: {str(e)}'}), 500

@app.route('/api/monitor/stream/<task_id>')
def monitor_stream(task_id: str):
    """SSE 流式推送监控数据"""
    def generate():
        try:
            with monitoring_lock:
                if task_id not in monitoring_tasks:
                    yield f"data: {json.dumps({'type': 'error', 'error': '任务不存在'})}\n\n"
                    return
                
                task = monitoring_tasks[task_id]
                chain = task['chain']
                token = task['token']
                interval = task['interval']
                stop_event = task['stop_event']
                seen_ids = task['seen_ids']
            
            # 发送初始数据
            try:
                resp = fetch_liquidity_history(chain, token, 200)
                if resp.get('code') == 0:
                    change_list = (resp.get('data') or {}).get('changeVOList') or []
                    referer = f"https://web3.okx.com/zh-hans/token/{chain}/{token}"
                    results = process_liquidity_data(change_list, referer)
                    
                    # 记录已看到的ID
                    for item in results:
                        if item.get('id'):
                            seen_ids.add(item['id'])
                    
                    yield f"data: {json.dumps({'type': 'init', 'data': results})}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'type': 'error', 'error': f'初始化失败: {str(e)}'})}\n\n"
            
            # 轮询循环
            while not stop_event.is_set():
                try:
                    resp = fetch_liquidity_history(chain, token, 200)
                    if resp.get('code') == 0:
                        change_list = (resp.get('data') or {}).get('changeVOList') or []
                        referer = f"https://web3.okx.com/zh-hans/token/{chain}/{token}"
                        results = process_liquidity_data(change_list, referer)
                        
                        # 找出新记录
                        new_items = []
                        for item in results:
                            item_id = item.get('id')
                            if item_id and item_id not in seen_ids:
                                new_items.append(item)
                                seen_ids.add(item_id)
                        
                        if new_items:
                            yield f"data: {json.dumps({'type': 'add', 'items': new_items})}\n\n"
                    else:
                        error_msg = resp.get('msg', '未知错误')
                        yield f"data: {json.dumps({'type': 'error', 'error': f'API错误: {error_msg}'})}\n\n"
                    
                    # 发送心跳
                    yield f"data: {json.dumps({'type': 'ping'})}\n\n"
                    
                except Exception as e:
                    yield f"data: {json.dumps({'type': 'error', 'error': f'轮询异常: {str(e)}'})}\n\n"
                
                # 等待间隔
                for _ in range(int(interval * 10)):
                    if stop_event.is_set():
                        break
                    time.sleep(0.1)
            
            yield f"data: {json.dumps({'type': 'close', 'message': '监控已停止'})}\n\n"
            
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'error': f'流式推送异常: {str(e)}'})}\n\n"
    
    return Response(generate(), mimetype='text/event-stream')

if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)

