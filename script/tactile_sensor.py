import serial
import time
import serial.tools.list_ports
from typing import Optional, List, Tuple

class PaxiniSensor:
    """
    帕西尼 GEN3 高速通信集成板专用的精简版通信类
    不使用自动回传模式，只用请求-响应模式
    """

    REQ_HEAD = b"\x55\xAA"
    RESP_HEAD = b"\xAA\x55"
    RESERVED = b"\x00"
    FUNC_READ = 0x03

    # 掌心相关地址常量（根据协议严格计算）
    PALM_FORCE_BASE = 0x0500          # 合力起始地址
    PALM_FIRST_OFFSET = 20 * 6        # 前20个是手指模组，每个6字节
    PALM_FORCE_STRIDE = 6             # 每个模组合力占6字节

    PALM_DIST_BASE = 0x3800           # 掌心分布力起始地址
    PALM_DIST_STRIDE = 0x100          # 每个掌心固定512字节块

    PALM_POINT_ADDR_START = 0x0066    # 掌心1的点数寄存器地址
    PALM_POINT_STRIDE = -2             # 向低地址递减

    NUM_OF_PALMS = 8                   # 掌心传感器数量
    NUM_OF_POINTS_PER_PALM = 9            # 每个掌心传感器测点数量
    
    
    def __init__(self, port: Optional[str] = None):
        """
        port: 串口名称，如 "COM3" 或 "/dev/ttyUSB0"
        如果为 None，会自动扫描并选择第一个可用串口
        """
        if port is None:
            ports = serial.tools.list_ports.comports()
            if not ports:
                raise ConnectionError("未检测到任何串口设备")
            port = ports[0].device
            print(f"自动选择串口: {port}")

        self.port = port
        self.ser = serial.Serial(
            port=port,
            baudrate=921600,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=1.0,
            write_timeout=1.0
        )
        print(f"帕西尼高速通信集成板连接成功: {port}")

    def _calc_lrc(self, data: bytes) -> int:
        """计算LRC校验（与协议完全一致）"""
        lrc_sum = sum(data) & 0xFF
        return ((~lrc_sum) + 1) & 0xFF

    def _build_request_frame(self, reg_addr: int, read_len: int) -> bytes:
        """构造读请求帧（只支持读，精简版）"""
        addr_bytes = reg_addr.to_bytes(2, "little")
        len_bytes = read_len.to_bytes(2, "little")
        frame = self.REQ_HEAD + self.RESERVED + bytes([self.FUNC_READ]) + addr_bytes + len_bytes
        lrc = self._calc_lrc(frame)
        return frame + bytes([lrc])

    def _send_and_receive(self, request: bytes) -> Optional[bytes]:
        """发送请求并接收完整响应（带LRC校验和错误处理）"""
        try:
            self.ser.reset_input_buffer()
            self.ser.reset_output_buffer()
            self.ser.write(request)
            time.sleep(0.05)  # 高速板响应很快，50ms足够

            # 读取响应（最多读1024字节，足够覆盖任何一次读取）
            response = b""
            start_time = time.time()
            while time.time() - start_time < 1.0:
                if self.ser.in_waiting:
                    response += self.ser.read(self.ser.in_waiting)
                    # 如果已经收到完整帧（长度字段可解析且数据足够），提前结束
                    if len(response) >= 8:
                        data_len = int.from_bytes(response[6:8], "little")
                        if len(response) >= 9 + data_len:
                            break
                time.sleep(0.001)

            if len(response) < 9:
                print("响应超时或数据过短")
                return None

            # 帧头校验
            if response[:2] != self.RESP_HEAD:
                print(f"响应帧头错误: {response[:2].hex()}")
                return None

            # LRC校验
            calc_lrc = self._calc_lrc(response[:-1])
            if calc_lrc != response[-1]:
                print(f"LRC校验失败: 计算={calc_lrc:02X} 实际={response[-1]:02X}")
                return None

            # 错误响应检查（功能码最高位为1表示错误）
            if response[3] & 0x80:
                print(f"设备返回错误，错误码: {response[3] & 0x7F:02X}")
                return None

            return response

        except Exception as e:
            print(f"通信异常: {e}")
            return None

    def read_register(self, reg_addr: int, read_len: int) -> Optional[bytes]:
        """通用寄存器读取（最多512字节，符合协议限制）"""
        if not (1 <= read_len <= 512):
            raise ValueError("读取长度必须在1-512字节之间")

        request = self._build_request_frame(reg_addr, read_len)
        response = self._send_and_receive(request)
        if response is None:
            return None

        data_len = int.from_bytes(response[6:8], "little")
        return response[8:8 + data_len]

    # ==================== 对外调用接口 ====================

    def get_palm_point_count(self, i: int) -> Optional[int]:
        """读取掌心传感器i的测点数量（i=1~8）"""
        if not 1 <= i <= 8:
            raise ValueError("掌心传感器编号必须为1-8")
        addr = self.PALM_POINT_ADDR_START + (i - 1) * self.PALM_POINT_STRIDE
        #print(f"Reading palm {i} point count from address {addr:04X}")
        data = self.read_register(addr, 2)
        if data is None:
            return None
        return int.from_bytes(data, "little")  # uint16位无符号

    def get_palm_resultant_force(self, i: int) -> Optional[Tuple[int, int, int]]:
        """读取掌心传感器i的合力（fx, fy, fz），单位待定（协议未明确，可能是0.1N或0.01N）"""
        if not 1 <= i <= 8:
            raise ValueError("掌心传感器编号必须为1-8")
        addr = self.PALM_FORCE_BASE + self.PALM_FIRST_OFFSET + (i - 1) * self.PALM_FORCE_STRIDE
        data = self.read_register(addr, 6)
        if not data or len(data) < 6:
            return None
        fx = int.from_bytes(data[0:2], "little", signed=True)
        fy = int.from_bytes(data[2:4], "little", signed=True)
        fz = int.from_bytes(data[4:6], "little", signed=True)
        fx = fx*0.1
        fy = fy*0.1
        fz = fz*0.1
        return fx, fy, fz

    def get_palm_distribution_force(self, i: int) -> Optional[List[Tuple[int, int, int]]]:
        """读取掌心传感器i的分布力，返回每个测点的 (fx, fy, fz) 列表"""

        addr = self.PALM_DIST_BASE + (i - 1) * self.PALM_DIST_STRIDE
        length = self.NUM_OF_POINTS_PER_PALM * 3
        data = self.read_register(addr, length)
        if not data or len(data) < length:
            return None
        
        forces = []
        for j in range(self.NUM_OF_POINTS_PER_PALM):
            offset = j * 3
            fx = data[offset] if data[offset] < 128 else data[offset] - 256
            fy = data[offset + 1] if data[offset + 1] < 128 else data[offset + 1] - 256
            fz = data[offset + 2]  # 0~255
            fx = fx*0.1
            fy = fy*0.1
            fz = fz*0.1
            forces.append((fx, fy, fz))
        return forces

    def close(self):
        """关闭串口"""
        if self.ser and self.ser.is_open:
            self.ser.close()
            print("串口已关闭")

    def raw_read_register_debug(self, reg_addr: int, read_len: int):
        """
        【关键调试函数】会打印完整的发送帧 + 接收原始帧（无论对错都打印）
        用于你确认协议是否真的完全正确
        """
        request = self._build_request_frame(reg_addr, read_len)
        print(f"\n=== 调试读取寄存器 地址=0x{reg_addr:04X} 长度={read_len} ===")
        print(f"发送帧: {request.hex().upper()}")

        self.ser.reset_input_buffer()
        self.ser.reset_output_buffer()
        self.ser.write(request)

        # 强制读取最多 1024 字节，超时1秒
        response = b""
        start = time.time()
        while time.time() - start < 1.0:
            if self.ser.in_waiting:
                response += self.ser.read(self.ser.in_waiting)
            time.sleep(0.001)

        print(f"接收原始接收帧 ({len(response)} 字节): ", end="")
        if response:
            print(response.hex().upper())
        else:
            print("【无任何数据返回】")

        # 仍然尝试正常解析，方便你看数据对不对
        if response and len(response) >= 9 and response[:2] == self.RESP_HEAD:
            calc_lrc = self._calc_lrc(response[:-1])
            print(f"LRC 计算值: {calc_lrc:02X}  实际值: {response[-1]:02X}  {'✓' if calc_lrc == response[-1] else '✗'}")
            data_len = int.from_bytes(response[6:8], "little")
            data = response[8:8+data_len]
            print(f"解析数据: {data.hex().upper()}  → 十进制: {int.from_bytes(data, 'little') if data else None}")
        print("-" * 60)

        # 返回解析后的数据（如果成功）
        if response and len(response) >= 9 + data_len:
            return data
        return None
    def debug_palm_all_with_raw(self):
        """超级调试版：把所有点数寄存器都用raw方式打印完整帧"""
        print("\n=== 掌心1-8 点数寄存器原始通信记录 ===\n")
        for i in range(1, 9):
            addr = self.PALM_POINT_ADDR_START + (i - 1) * self.PALM_POINT_STRIDE
            #addr = 0x0010 + 
            self.raw_read_register_debug(addr, 2)
            time.sleep(0.1)
            

# ==================== 使用示例 ====================
if __name__ == "__main__":
    # 替换成你的实际串口
    sensor = PaxiniSensor(port="/dev/ttyACM0")  
    # 示例：读取掌心1的数据
    # print("掌心1 测点数:", sensor.get_palm_point_count(1))
    # print("掌心1 合力:", sensor.get_palm_resultant_force(1))
    while (1):
        for i in range(3, 6):
            resultant = sensor.get_palm_resultant_force(i+1)
            if resultant:
                fx, fy, fz = resultant
                print(f"掌心{i+1} 合力: fx={fx} fy={fy} fz={fz}")
        dist_forces = sensor.get_palm_distribution_force(4)
        if dist_forces:
            print("掌心4 分布力:")
            for idx, (fx, fy, fz) in enumerate(dist_forces):
                print(f"  点{idx+1}: fx={fx} fy={fy} fz={fz}")
        
        time.sleep(0.01)

    sensor.close()