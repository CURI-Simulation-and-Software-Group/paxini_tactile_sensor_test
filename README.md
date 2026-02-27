# 帕西尼 (Paxini) GEN3 触觉传感器通信库

这是一个针对帕西尼 GEN3 高速通信集成板的 Python 通信库，支持通过串口与触觉传感器进行实时数据交互。

## 📋 项目概述

该项目提供了两个主要的通信模块：

- **`tactile_sensor.py`** - 精简版通信类，采用请求-响应模式，用于实际应用
- **`Read_Single_Sensor_Hand.py`** - 完整版通信程序，支持自动回传模式，用于调试和协议验证

## 🎯 核心功能

### 掌心传感器数据读取
- 读取掌心传感器的**测点数量**
- 读取掌心传感器的**合力** (Fx, Fy, Fz)
- 读取掌心传感器的**分布力**（每个测点的三轴力数据）

### 设备通信
- 支持高速串口通信 (921600 baud)
- 完整的协议帧构建和 LRC 校验
- 错误处理和重试机制
- 自动串口检测与连接

## 📦 项目结构

```
paxini_test/
├── README.md                           # 项目文档
└── script/
    ├── tactile_sensor.py              # 核心通信库（推荐使用）
    └── Read_Single_Sensor_Hand.py     # 完整通信程序（调试用）
```

## 🚀 快速开始

### 环境要求

- Python 3.6+
- `pyserial` 库

### 安装依赖

```bash
pip install pyserial
```

### 基本使用

```python
from tactile_sensor import PaxiniSensor

# 创建传感器实例（自动检测第一个可用串口）
sensor = PaxiniSensor()

# 或指定特定串口
sensor = PaxiniSensor(port="/dev/ttyACM0")

# 读取掌心传感器 1 的测点数量
point_count = sensor.get_palm_point_count(1)
print(f"掌心1 的测点数: {point_count}")

# 读取掌心传感器 1 的合力 (Fx, Fy, Fz)
fx, fy, fz = sensor.get_palm_resultant_force(1)
print(f"掌心1 合力: Fx={fx} N, Fy={fy} N, Fz={fz} N")

# 读取掌心传感器 4 的分布力（所有测点）
dist_forces = sensor.get_palm_distribution_force(4)
if dist_forces:
    for idx, (fx, fy, fz) in enumerate(dist_forces):
        print(f"  点{idx+1}: Fx={fx} N, Fy={fy} N, Fz={fz} N")

# 关闭连接
sensor.close()
```

### 实时数据采集示例

```python
import time
from tactile_sensor import PaxiniSensor

sensor = PaxiniSensor(port="/dev/ttyACM0")

try:
    while True:
        # 读取掌心 3-5 的合力
        for i in range(3, 6):
            resultant = sensor.get_palm_resultant_force(i)
            if resultant:
                fx, fy, fz = resultant
                print(f"掌心{i} 合力: Fx={fx:.2f} Fy={fy:.2f} Fz={fz:.2f}")
        
        time.sleep(0.01)  # 100Hz 采样率
except KeyboardInterrupt:
    print("采集中断")
finally:
    sensor.close()
```

## 📊 API 参考

### `PaxiniSensor` 类

#### 初始化
```python
PaxiniSensor(port: Optional[str] = None)
```
- `port`: 串口名称（如 "COM3" 或 "/dev/ttyUSB0"），为 None 时自动选择第一个可用串口

#### 核心方法

##### `get_palm_point_count(i: int) -> Optional[int]`
获取掌心传感器 i 的测点数量
- **参数**: `i` - 掌心编号 1-8
- **返回**: 测点数量，失败返回 None

##### `get_palm_resultant_force(i: int) -> Optional[Tuple[int, int, int]]`
获取掌心传感器 i 的合力
- **参数**: `i` - 掌心编号 1-8
- **返回**: (Fx, Fy, Fz) 三元组，单位 0.1N，失败返回 None

##### `get_palm_distribution_force(i: int) -> Optional[List[Tuple[int, int, int]]]`
获取掌心传感器 i 的分布力（每个测点的三轴力）
- **参数**: `i` - 掌心编号 1-8
- **返回**: [(Fx₁, Fy₁, Fz₁), (Fx₂, Fy₂, Fz₂), ...] 列表，单位 0.1N，失败返回 None

##### `read_register(reg_addr: int, read_len: int) -> Optional[bytes]`
通用寄存器读取接口
- **参数**:
  - `reg_addr`: 寄存器地址（16 位）
  - `read_len`: 读取长度（1-512 字节）
- **返回**: 原始数据字节，失败返回 None

##### `close()`
关闭串口连接

#### 调试方法

##### `raw_read_register_debug(reg_addr: int, read_len: int)`
【调试用】打印完整的发送帧和接收原始帧
- 用于验证协议是否正确
- 会输出所有通信细节包括 LRC 校验结果

##### `debug_palm_all_with_raw()`
【调试用】打印所有掌心测点数量寄存器的原始通信记录

## 🔧 完整通信程序使用

`Read_Single_Sensor_Hand.py` 提供了更详细的通信调试功能：

```bash
python script/Read_Single_Sensor_Hand.py
```

该程序支持：
- 自动回传模式（Auto-Push）
- 手动请求-响应模式
- 实时数据监听
- 详细的日志记录（输出到 `sensor_comm.log`）
- 完整的协议帧验证

## 📝 协议规范

### 通信参数
- **波特率**: 921600 bps
- **数据位**: 8
- **校验位**: 无
- **停止位**: 1

### 帧结构（请求-响应模式）

**请求帧格式**:
```
[帧头(2)] [预留(1)] [功能码(1)] [寄存器地址(2)] [数据长度(2)] [数据] [LRC(1)]
[55 AA]   [00]      [03/10]     [地址LE]       [长度LE]    [...]  [校验]
```

**响应帧格式**:
```
[帧头(2)] [预留(1)] [功能码(1)] [寄存器地址(2)] [数据长度(2)] [数据] [LRC(1)]
[AA 55]   [00]      [03/10]     [地址LE]       [长度LE]    [...]  [校验]
```

### 关键寄存器地址

| 功能 | 地址 | 说明 |
|------|------|------|
| 版本号 | 0x0000 | 15 字节的版本字符串 |
| 掌心合力基址 | 0x0500 | 手指20个(120字节) + 掌心偏移 |
| 掌心分布力基址 | 0x3800 | 每个掌心占 0x100(256) 字节块 |
| 掌心1点数 | 0x0066 | 向低地址递减 |

- **掌心编号**: 1-8
- **每个掌心的测点数**: 9 个

## ⚠️ 注意事项

1. **串口独占**: 同一时间只能有一个程序连接到传感器
2. **波特率匹配**: 必须使用 921600 baud，否则通信失败
3. **LRC 校验**: 所有帧都包含 LRC 校验，收到错误帧会自动丢弃
4. **超时处理**: 如果设备无响应，会在 1 秒后超时
5. **数据单位**: 合力和分布力数据单位为 0.1N（需自行乘以 0.1 转换为 Newton）
6. **内存管理**: 使用完毕必须调用 `close()` 释放串口资源

## 🐛 故障排除

### 找不到串口
```
错误: 未找到可用串口
```
**解决方案**:
- 检查设备是否正确连接
- 使用 `lsusb` (Linux) 或设备管理器 (Windows) 确认设备
- 检查 USB 驱动程序是否已安装

### 通信超时
```
响应超时或数据过短
```
**解决方案**:
- 检查波特率配置（应为 921600）
- 验证 USB 线缆连接质量
- 尝试降低读取数据长度
- 增加通信延迟 (`time.sleep()`)

### LRC 校验失败
```
LRC 校验失败: 计算=XX 实际=YY
```
**解决方案**:
- 检查串口连接稳定性
- 使用 `raw_read_register_debug()` 检查原始帧
- 尝试重新初始化连接

## 📄 许可证

此项目用于学术研究和开发使用。

## 👥 联系与支持

如有问题或建议，请提交 Issue 或联系开发团队。

---

**最后更新**: 2026年2月27日
