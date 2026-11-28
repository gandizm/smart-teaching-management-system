# 智慧教学管理系统（数据结构与算法基础课程项目）

基于 **Python + Flask + 零依赖 Canvas 可视化前端** 构建的《智慧教学管理系统》。所有核心数据结构与核心算法均采用纯手写实现，不依赖内置排序/堆/正则检索库。

当前演示版本在 `main` 分支。组长的原始版本也可以单独查看。[打开组长原版](https://github.com/gandizm/smart-teaching-management-system/tree/leader-original)

## 界面预览

| 经典蓝（默认） | 夜间蓝 |
| --- | --- |
| [![经典蓝下的数据总览](docs/preview/classic-blue.png)](docs/preview/classic-blue.png) | [![夜间蓝下的数据总览](docs/preview/night-blue.png)](docs/preview/night-blue.png) |

顶栏「配色」可以随时切换，浏览器会记住选择。正在填写的表单和已经运行的算法实验结果都会保留。

## 在本机运行

已在 Python 3.11 上验证。下载并解压仓库，或使用 Git 克隆后，在包含 `app.py` 的目录打开终端。首次运行时安装 Flask，然后启动系统。

```powershell
python -m pip install Flask
python app.py
```

启动后浏览器会自动打开本机的系统页面。Windows 也可以双击根目录的 `启动智慧教学管理系统.cmd`。默认管理员账号是 `admin`，密码是 `admin123`。顶栏可以切换演示身份。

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

## 前端源码阅读顺序

从导航入口选择功能模块，再顺着该模块的读取、显示和提交函数阅读。学生名册、成绩录入和考勤登记集中在学生模块。[导航入口](static/js/app.js) · [九个页面模块](static/js/views) · [学生模块](static/js/views/students.js)

页面通过 API 客户端访问 Flask，共享弹窗、状态提示和指标展示。[API 客户端](static/js/api.js) · [界面函数](static/js/ui.js)

两套配色集中在一份色表中。侧栏、表单、表格和 Canvas 图表共用这些颜色。[主题色表](static/css/themes.css) · [配色切换](static/js/theme.js) · [全站布局](static/css/style.css) · [组件样式](static/css/components.css)

## 运行自动化测试

```powershell
python -m pip install pytest
python -m pytest -v
```
