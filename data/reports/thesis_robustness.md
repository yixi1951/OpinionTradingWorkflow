# 稳健性：Fama–MacBeth

主因子为 sent_llm、bullishness，词典 sent_dict 为基线。控制变量为滞后收益与关注度。
excess_ew 用当日样本等权平均收益作市场，不是沪深 300 指数本身。
high_attention 保留关注度不低于样本中位数的观测。

| 设定 | 因子 | h | 系数 | t | 观测 |
|------|------|---|------|---|------|
| baseline | sent_llm | 1 | 0.0008 | 1.26 | 1031 |
| baseline | sent_llm | 3 | 0.0024 | 1.16 | 897 |
| baseline | sent_llm | 5 | 0.0044 | 1.51 | 791 |
| baseline | bullishness | 1 | 0.0022 | 1.24 | 1031 |
| baseline | bullishness | 3 | 0.0061 | 2.25 | 897 |
| baseline | bullishness | 5 | 0.0036 | 0.81 | 791 |
| baseline | sent_dict | 1 | 0.0127 | 0.83 | 1031 |
| baseline | sent_dict | 3 | 0.0096 | 0.41 | 897 |
| baseline | sent_dict | 5 | 0.0002 | 0.01 | 791 |
| winsor_1_99 | sent_llm | 1 | 0.0009 | 1.29 | 1031 |
| winsor_1_99 | sent_llm | 3 | 0.0023 | 1.14 | 897 |
| winsor_1_99 | sent_llm | 5 | 0.0046 | 1.53 | 791 |
| winsor_1_99 | bullishness | 1 | 0.0022 | 1.26 | 1031 |
| winsor_1_99 | bullishness | 3 | 0.0059 | 2.17 | 897 |
| winsor_1_99 | bullishness | 5 | 0.0034 | 0.76 | 791 |
| winsor_1_99 | sent_dict | 1 | 0.0130 | 0.85 | 1031 |
| winsor_1_99 | sent_dict | 3 | 0.0098 | 0.42 | 897 |
| winsor_1_99 | sent_dict | 5 | 0.0032 | 0.09 | 791 |
| excess_ew | sent_llm | 1 | 0.0008 | 1.26 | 1031 |
| excess_ew | sent_llm | 3 | 0.0024 | 1.16 | 897 |
| excess_ew | sent_llm | 5 | 0.0044 | 1.51 | 791 |
| excess_ew | bullishness | 1 | 0.0021 | 1.17 | 1031 |
| excess_ew | bullishness | 3 | 0.0060 | 2.19 | 897 |
| excess_ew | bullishness | 5 | 0.0033 | 0.74 | 791 |
| excess_ew | sent_dict | 1 | 0.0127 | 0.83 | 1031 |
| excess_ew | sent_dict | 3 | 0.0096 | 0.41 | 897 |
| excess_ew | sent_dict | 5 | 0.0002 | 0.00 | 791 |
| high_attention | sent_llm | 1 | 0.0048 | 2.03 | 545 |
| high_attention | sent_llm | 3 | 0.0110 | 1.65 | 424 |
| high_attention | sent_llm | 5 | 0.0142 | 1.83 | 329 |
| high_attention | bullishness | 1 | 0.0045 | 4.42 | 545 |
| high_attention | bullishness | 3 | 0.0057 | 1.35 | 424 |
| high_attention | bullishness | 5 | -0.0008 | -0.10 | 329 |
| high_attention | sent_dict | 1 | 0.0499 | 1.46 | 545 |
| high_attention | sent_dict | 3 | -0.0199 | -0.20 | 424 |
| high_attention | sent_dict | 5 | -0.1373 | -0.94 | 329 |
