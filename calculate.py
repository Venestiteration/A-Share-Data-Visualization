from libs.Ashare import *     # 股票数据库    https://github.com/mpquant/Ashare
from libs.MyTT import *
import logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def calculate_technical_indicators(df):
    """
    计算技术指标
    
    Args:
        df: 股票数据DataFrame
    
    Returns:
        DataFrame: 包含技术指标的DataFrame
    """
    if df.empty or len(df) < 20:  # 至少需要20条数据
        return df
    
    close = df['close'].values
    high = df['high'].values
    low = df['low'].values
    volume = df['volume'].values
    
    try:
        # 计算均线
        df['MA5'] = MA(close, 5)
        df['MA10'] = MA(close, 10)
        df['MA20'] = MA(close, 20)
        df['MA60'] = MA(close, 60)
        
        # 计算MACD
        dif, dea, macd = MACD(close)
        df['MACD_DIF'] = dif
        df['MACD_DEA'] = dea
        df['MACD'] = macd
        
        # 计算KDJ
        k, d, j = KDJ(close, high, low)
        df['KDJ_K'] = k
        df['KDJ_D'] = d
        df['KDJ_J'] = j
        
        # 计算RSI
        df['RSI'] = RSI(close, 14)
        
        # 计算布林带
        upper, mid, lower = BOLL(close)
        df['BOLL_UPPER'] = upper
        df['BOLL_MID'] = mid
        df['BOLL_LOWER'] = lower
        
        # 计算成交量均线
        df['VOL_MA5'] = MA(volume, 5)
        df['VOL_MA10'] = MA(volume, 10)
        
        logger.debug(f"成功计算技术指标，数据长度: {len(df)}")
        
    except Exception as e:
        logger.error(f"计算技术指标失败: {e}")
    
    return df