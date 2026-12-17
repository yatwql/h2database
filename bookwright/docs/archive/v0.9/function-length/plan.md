# 函数长度棘轮 · 计划

1. 把「超过提醒线的函数」的读数提成一处（`lib/_file_length.functions_over`），`report health`
   与判据共用。
2. 在 `audit/file_length.py` 里按文件计数并与 `baselines/function-length.json` 比，判红时点名
   文件与两个数字；`--update-baseline` 负责重记。
3. 首次登记：当前 58 个超长函数、分布在 42 个文件的计数记为初值。
4. 补测试：计数正确、等于记录通过、变多判红并点名、变少通过并提示收紧、基线缺失只报读数、
   `--update-baseline` 写入。
