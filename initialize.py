from libs.Ashare import *     # 股票数据库    https://github.com/mpquant/Ashare
from libs.MyTT import *
import akshare as ak
import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
import time

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def get_stock_list(exclude_st=True, exclude_bjse=True, exclude_kc=False):
    """
    获取A股股票列表
    
    Args:
        exclude_st: 是否排除ST/*ST股票
    
    Returns:
        DataFrame: 包含股票代码和名称的DataFrame
    """
    try:
        stock_list = ak.stock_info_a_code_name()
        if exclude_st:
            # 剔除 ST/*ST
            stock_list = stock_list[~stock_list['name'].str.contains('ST', case=False)]
        if exclude_bjse:
            # 剔除北交所股票 (代码以 83, 87, 88 开头)
            stock_list = stock_list[~stock_list['code'].str.startswith(('8', '4', '9'))]
        if exclude_kc:
            # 剔除科创板股票 (代码以 68 开头)
            stock_list = stock_list[~stock_list['code'].str.startswith('68')]
        logger.info(f"成功获取股票列表，共 {len(stock_list)} 只股票")
        return stock_list
    except Exception as e:
        logger.error(f"获取股票列表失败: {e}")
        return pd.DataFrame(columns=['code', 'name'])

def correct_stock_code(ak_code):
    """
    转换股票代码格式
    
    Args:
        ak_code: akshare格式的股票代码
    
    Returns:
        str: 转换后的股票代码格式 (sh000001/sz000001)
    """
    if ak_code.startswith('6'):
        return 'sh' + ak_code
    elif ak_code.startswith(('0', '3')):
        return 'sz' + ak_code
    return None

def get_stock_data(code, count=30, frequency='1d', end_date=None):
    """
    获取股票历史数据
    
    Args:
        code: 股票代码
        count: 数据条数
        frequency: 频率 ('1d', '1w', '1m', '5m', etc.)
        end_date: 结束日期
    
    Returns:
        DataFrame: 股票历史数据
    """
    try:
        ts_code = correct_stock_code(code)
        if ts_code is None:
            return pd.DataFrame()
        
        df = get_price(ts_code, frequency=frequency, count=count, end_date=end_date)
        if df.empty:
            logger.warning(f"股票 {code} 数据为空")
            return pd.DataFrame()
        
        return df
    except Exception as e:
        logger.error(f"获取股票 {code} 数据失败: {e}")
        return pd.DataFrame()