from libs.Ashare import *     # 股票数据库    https://github.com/mpquant/Ashare
from libs.MyTT import *
from initialize import get_stock_list, get_stock_data
from calculate import calculate_technical_indicators
from strategy import SCREENING_STRATEGIES
import logging
import time

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def filter_stocks(stock_list, filter_conditions, count=30, frequency='1d',
                 end_date=None, max_stocks=None, delay=0.1, retry_delay=2.0):
    """
    通用股票筛选函数
    
    Args:
        stock_list: 股票列表DataFrame
        filter_conditions: 筛选条件函数列表
        count: 历史数据条数
        frequency: 数据频率
        end_date: 结束日期
        max_stocks: 最大处理股票数量 (None表示全部)
        delay: 请求延迟时间(秒)，避免频繁请求
        retry_delay: 空数据重试间隔(秒)
    
    Returns:
        list: 符合条件的股票列表，每个元素为 (code, name, details)
    """
    target_stocks = []
    
    if max_stocks:
        stock_list = stock_list.head(max_stocks)
    
    logger.info(f"开始处理 {len(stock_list)} 只股票...")
    
    for idx, (_, row) in enumerate(stock_list.iterrows()):
        code, name = row['code'], row['name']
        
        if idx > 0 and delay > 0:
            time.sleep(delay)  # 避免频繁请求
        
        logger.info(f"处理进度: {idx+1}/{len(stock_list)} - {code} {name}")
        
        history_count = count
        attempt = 0
        # 获取股票数据
        while attempt < 3:
            df = get_stock_data(code, history_count, frequency, end_date)
            print(f"获取 {code} 数据 {len(df)} 条")

            if not df.empty:
                break
            attempt += 1
            if attempt < 3:
                logger.warning(f"{code} 数据为空，{retry_delay:g}s 后重试 ({attempt}/2)...")
                time.sleep(retry_delay)

        if df.empty:
            logger.error(f"获取股票 {code} 数据失败，跳过...")
            continue

        # 计算技术指标
        df = calculate_technical_indicators(df)
        # print('MA5:', df['MA5'].iloc[-1] if 'MA5' in df.columns else 'N/A',
        #       'MA10:', df['MA10'].iloc[-1] if 'MA10' in df.columns else 'N/A',
        #       'MA20:', df['MA20'].iloc[-1] if 'MA20' in df.columns else 'N/A')
        if df.empty:
            print('未计算出技术指标')
            continue
        
        # 应用筛选条件
        passed = True
        details = {}
        
        for condition_name, condition_func in filter_conditions.items():
            try:
                result = condition_func(df)
                if isinstance(result, tuple):
                    condition_passed, condition_details = result
                    details[condition_name] = condition_details
                else:
                    condition_passed = result
                    details[condition_name] = condition_passed
                
                if not condition_passed:
                    passed = False
                    break
                    
            except Exception as e:
                logger.warning(f"应用条件 {condition_name} 失败: {e}")
                passed = False
                break
        
        if passed:
            target_stocks.append((code, name, details))
            logger.info(f"股票 {code} {name} 符合筛选条件")
    
    return target_stocks

def screen_stocks(strategy_name="ma_breakout", count=30, frequency='1d', 
                 end_date=None, max_stocks=100, output_file=None):
    """
    执行股票筛选
    
    Args:
        strategy_name: 策略名称
        count: 历史数据条数
        frequency: 数据频率
        end_date: 结束日期
        max_stocks: 最大处理股票数量
        output_file: 输出文件名
    
    Returns:
        DataFrame: 筛选结果
    """
    if strategy_name not in SCREENING_STRATEGIES:
        available_strategies = list(SCREENING_STRATEGIES.keys())
        logger.error(f"策略 '{strategy_name}' 不存在。可用策略: {available_strategies}")
        return pd.DataFrame()
    
    strategy = SCREENING_STRATEGIES[strategy_name]
    logger.info(f"开始执行策略: {strategy['name']}")
    
    # 获取股票列表
    stock_list = get_stock_list()
    if stock_list.empty:
        return pd.DataFrame()
    
    # 筛选股票
    results = filter_stocks(
        stock_list, 
        strategy['conditions'], 
        count=count,
        frequency=frequency,
        end_date=end_date,
        max_stocks=max_stocks,
        delay=0.2
    )
    
    # 处理结果
    if results:
        # 转换为DataFrame
        results_list = []
        for code, name, details in results:
            result_dict = {'代码': code, '名称': name}
            # 添加详细的筛选条件结果
            for cond_name, cond_result in details.items():
                if isinstance(cond_result, str):
                    result_dict[cond_name] = cond_result
                else:
                    result_dict[cond_name] = str(cond_result)
            results_list.append(result_dict)
        
        results_df = pd.DataFrame(results_list)
        
        # 保存结果
        if output_file:
            if output_file.endswith('.xlsx'):
                results_df.to_excel(output_file, index=False)
            elif output_file.endswith('.csv'):
                results_df.to_csv(output_file, index=False, encoding='utf-8-sig')
            logger.info(f"结果已保存到: {output_file}")
        
        logger.info(f"筛选完成，找到 {len(results_df)} 只符合条件的股票")
        return results_df
    else:
        logger.info("未找到符合条件的股票")
        return pd.DataFrame()
