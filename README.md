# 智慧教学管理系统（数据结构与算法基础课程项目）

基于 **Python + Flask + 零依赖 Canvas 可视化前端** 构建的《智慧教学管理系统》。所有核心数据结构与核心算法均采用纯手写实现，不依赖内置排序/堆/正则检索库。

## 一键启动

双击根目录下的 **`启动智慧教学管理系统.cmd`** 即可自动启动服务并在浏览器弹出系统界面。

或使用命令行启动：

```powershell
& "D:\anaconda\python.exe" app.py
```

- 默认管理员账号：`admin` / `admin123`（也可在系统顶栏一键切换「管理员 / 教师 / 学生」视角）

## 核心手写数据结构与算法

- **手写数据结构 (`core/data_structures/`)**
  - `HashTable` (`hash_table.py`): 链地址法哈希表 + 多项式滚动哈希 + 负载因子 > 0.75 自动 2 倍扩容
  - `Trie` (`trie.py`): 支持中文/英文前缀检索与子串后缀索引的 Trie 前缀树
  - `BinaryHeap` (`binary_heap.py`): 手写最大堆/最小堆优先队列（用于学业预警 Top-K 与通知调度）
  - `AdjacencyGraphIndex` (`graph_index.py`): 基于手写哈希表的 `Course ↔ Teacher ↔ Student` 多对多邻接表索引
  - `DoublyLinkedList` (`linked_list.py`): 哨兵节点双向链表（用于系统审计日志存储）
- **手写核心算法 (`core/algorithms/`)**
  - `sorting.py`: 迭代三路快排 (`QuickSort`)、稳定归并排序 (`MergeSort`)、原地堆排序 (`HeapSort`)、插入排序、冒泡排序，支持多关键字复合排序及比较/交换次数统计
  - `searching.py`: 顺序查找、手写二分精确查找与 `lower_bound`/`upper_bound` 区间查找、哈希查找
  - `string_matching.py`: 朴素暴力匹配与手写 KMP (`next`/LPS 数组 + 命中下标高亮)
  - `benchmark.py`: 排序、精确查找、模糊匹配三大算法性能基准实验室

## 运行自动化测试

```powershell
& "D:\anaconda\python.exe" -m pytest -v
```
