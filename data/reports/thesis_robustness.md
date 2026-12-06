# 稳健性：Fama–MacBeth

主因子为 sent_llm、bullishness，词典 sent_dict 为基线。控制变量为滞后收益与关注度。
excess_ew 减去当日样本等权平均收益。日截距会把它吸收掉，所以它不是独立检验。
沪深 300 也是同一个交易日的常数，减进 Fama–MacBeth 的被解释变量不会改变斜率。
相对指数的检验放在高低组组合里，见 thesis_hs300_spread.csv。
high_attention 保留关注度不低于样本中位数的观测。

| 设定 | 因子 | h | 系数 | t | 观测 | 交易日 |
|------|------|---|------|---|------|--------|
| baseline | sent_llm | 1 | 0.0008 | 1.26 | 1031 | 49 |
| baseline | sent_llm | 3 | 0.0024 | 1.16 | 897 | 47 |
| baseline | sent_llm | 5 | 0.0044 | 1.51 | 791 | 45 |
| baseline | bullishness | 1 | 0.0022 | 1.24 | 1031 | 49 |
| baseline | bullishness | 3 | 0.0061 | 2.25 | 897 | 47 |
| baseline | bullishness | 5 | 0.0036 | 0.81 | 791 | 45 |
| baseline | sent_dict | 1 | 0.0127 | 0.83 | 1031 | 49 |
| baseline | sent_dict | 3 | 0.0096 | 0.41 | 897 | 47 |
| baseline | sent_dict | 5 | 0.0002 | 0.01 | 791 | 45 |
| winsor_1_99 | sent_llm | 1 | 0.0009 | 1.29 | 1031 | 49 |
| winsor_1_99 | sent_llm | 3 | 0.0023 | 1.14 | 897 | 47 |
| winsor_1_99 | sent_llm | 5 | 0.0046 | 1.53 | 791 | 45 |
| winsor_1_99 | bullishness | 1 | 0.0022 | 1.26 | 1031 | 49 |
| winsor_1_99 | bullishness | 3 | 0.0059 | 2.17 | 897 | 47 |
| winsor_1_99 | bullishness | 5 | 0.0034 | 0.76 | 791 | 45 |
| winsor_1_99 | sent_dict | 1 | 0.0130 | 0.85 | 1031 | 49 |
| winsor_1_99 | sent_dict | 3 | 0.0098 | 0.42 | 897 | 47 |
| winsor_1_99 | sent_dict | 5 | 0.0032 | 0.09 | 791 | 45 |
| excess_ew | sent_llm | 1 | 0.0008 | 1.26 | 1031 | 49 |
| excess_ew | sent_llm | 3 | 0.0024 | 1.16 | 897 | 47 |
| excess_ew | sent_llm | 5 | 0.0044 | 1.51 | 791 | 45 |
| excess_ew | bullishness | 1 | 0.0021 | 1.17 | 1031 | 49 |
| excess_ew | bullishness | 3 | 0.0060 | 2.19 | 897 | 47 |
| excess_ew | bullishness | 5 | 0.0033 | 0.74 | 791 | 45 |
| excess_ew | sent_dict | 1 | 0.0127 | 0.83 | 1031 | 49 |
| excess_ew | sent_dict | 3 | 0.0096 | 0.41 | 897 | 47 |
| excess_ew | sent_dict | 5 | 0.0002 | 0.00 | 791 | 45 |
| high_attention | sent_llm | 1 | 0.0048 | 2.03 | 545 | 23 |
| high_attention | sent_llm | 3 | 0.0110 | 1.65 | 424 | 21 |
| high_attention | sent_llm | 5 | 0.0142 | 1.83 | 329 | 19 |
| high_attention | bullishness | 1 | 0.0045 | 4.42 | 545 | 23 |
| high_attention | bullishness | 3 | 0.0057 | 1.35 | 424 | 21 |
| high_attention | bullishness | 5 | -0.0008 | -0.10 | 329 | 19 |
| high_attention | sent_dict | 1 | 0.0499 | 1.46 | 545 | 23 |
| high_attention | sent_dict | 3 | -0.0199 | -0.20 | 424 | 21 |
| high_attention | sent_dict | 5 | -0.1373 | -0.94 | 329 | 19 |

## 相对沪深 300 的高低组

每个交易日把情绪高于截面中位数的股票当作高组，低于中位数的当作低组。
两边都至少两只股票才保留这一天。高组超额是高组平均收益减去沪深 300 同一 horizon 的收益。
高低组之差里，指数收益会抵消，所以它检验的是排序，不是绝对跑赢指数。

| 因子 | h | 天数 | 高低组差 | t | 高组超额 | t | 低组超额 | t |
|------|---|------|----------|---|----------|---|----------|---|
| sent_llm | 1 | 12 | 0.0012 | 0.7162 | 0.0002 | 0.0843 | -0.0010 | -0.6388 |
| sent_llm | 3 | 10 | 0.0017 | 0.2993 | 0.0009 | 0.1185 | -0.0008 | -0.2054 |
| sent_llm | 5 | 8 | 0.0104 | 2.7145 | 0.0096 | 1.6865 | -0.0008 | -0.2139 |
| bullishness | 1 | 18 | -0.0004 | -0.1505 | 0.0004 | 0.1947 | 0.0008 | 0.3801 |
| bullishness | 3 | 16 | 0.0009 | 0.1466 | 0.0019 | 0.3861 | 0.0010 | 0.1994 |
| bullishness | 5 | 14 | 0.0031 | 0.3216 | 0.0051 | 1.0720 | 0.0020 | 0.2348 |
| sent_dict | 1 | 18 | -0.0008 | -0.2818 | 0.0007 | 0.2890 | 0.0014 | 0.7245 |
| sent_dict | 3 | 16 | -0.0037 | -0.6835 | 0.0021 | 0.4118 | 0.0058 | 1.2485 |
| sent_dict | 5 | 14 | -0.0054 | -0.7842 | 0.0053 | 1.0434 | 0.0108 | 1.5543 |
