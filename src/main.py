import sys
import struct
import heapq
import os

# ==========================================
# PHẦN 0: CẤU HÌNH ĐƯỜNG DẪN TỰ ĐỘNG
# ==========================================
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
DATA_DIR = os.path.join(PROJECT_ROOT, "data")

def get_file_path(filename):
    return os.path.join(DATA_DIR, filename)

# ==========================================
# PHẦN 1: CẤU TRÚC HUFFMAN
# ==========================================
class Node:
    def __init__(self, hex_val, freq, node_id):
        self.hex = hex_val
        self.freq = freq
        self.id = node_id
        self.left = None
        self.right = None

    def __lt__(self, other):
        if self.freq != other.freq:
            return self.freq < other.freq
        return self.id < other.id

def build_tree(freq_map):
    nodes = []
    for hex_val, freq in freq_map.items():
        nodes.append(Node(hex_val, freq, 0))

    nodes.sort(key=lambda x: x.hex) # Sort để ổn định cấu trúc cây

    pq = []
    sequence = 0
    for node in nodes:
        node.id = sequence
        sequence += 1
        heapq.heappush(pq, node)

    if len(pq) == 1:
        only = heapq.heappop(pq)
        root = Node(-1, only.freq, sequence)
        sequence += 1
        root.left = only
        return root

    while len(pq) > 1:
        left = heapq.heappop(pq)
        right = heapq.heappop(pq)
        parent = Node(-1, left.freq + right.freq, sequence)
        sequence += 1
        parent.left = left
        parent.right = right
        heapq.heappush(pq, parent)

    return pq[0]

def generate_codes(node, code, huffman_codes):
    if node is None: return
    if node.left is None and node.right is None:
        huffman_codes[node.hex] = "0" if code == "" else code
        return
    generate_codes(node.left, code + "0", huffman_codes)
    generate_codes(node.right, code + "1", huffman_codes)

# ==========================================
# PHẦN 2: XỬ LÝ ẢNH BMP
# ==========================================
class BMPImage:
    def __init__(self):
        self.width = 0
        self.height = 0
        self.pixels = []

def read_bmp(filename):
    if not os.path.exists(filename):
        raise FileNotFoundError(f"Khong tim thay: {filename}")
    with open(filename, 'rb') as f:
        header_data = f.read(54)
        if len(header_data) < 54: raise ValueError("Loi BMP Header")
        
        bmp_header = struct.unpack_from('<IIii', header_data, 10)
        data_offset, width, height = bmp_header[0], bmp_header[2], bmp_header[3]
        padding = (4 - (width * 3) % 4) % 4
        
        img = BMPImage()
        img.width, img.height = width, abs(height)
        img.pixels = [0] * (img.width * img.height)
        
        f.seek(data_offset)
        is_bottom_up = (height > 0)
        
        for i in range(img.height):
            row_idx = (img.height - 1 - i) if is_bottom_up else i
            row_data = f.read(width * 3)
            f.seek(padding, 1)
            for j in range(width):
                b, g, r = row_data[j*3], row_data[j*3+1], row_data[j*3+2]
                img.pixels[row_idx * width + j] = (r << 16) | (g << 8) | b
    return img

def write_bmp(filename, img):
    padding = (4 - (img.width * 3) % 4) % 4
    data_size = (img.width * 3 + padding) * img.height
    file_size = 54 + data_size
    with open(filename, 'wb') as f:
        f.write(b'BM')
        f.write(struct.pack('<I', file_size))
        f.write(struct.pack('<H', 0) * 2)
        f.write(struct.pack('<I', 54))
        f.write(struct.pack('<I', 40))
        f.write(struct.pack('<iiHHIIiiII', img.width, img.height, 1, 24, 0, data_size, 0, 0, 0, 0))
        
        pad_bytes = b'\x00' * padding
        for i in range(img.height - 1, -1, -1):
            row_start = i * img.width
            row_bytes = bytearray()
            for val in img.pixels[row_start : row_start + img.width]:
                row_bytes.extend([(val & 0xFF), (val >> 8) & 0xFF, (val >> 16) & 0xFF])
            f.write(row_bytes)
            f.write(pad_bytes)

# ==========================================
# PHẦN 3: LOGIC CHÍNH
# ==========================================
def write_bits_to_buffer(bit_str, buffer_state, out_file):
    curr_byte, count = buffer_state
    for char in bit_str:
        curr_byte = (curr_byte << 1) | int(char)
        count += 1
        if count == 8:
            out_file.write(struct.pack('B', curr_byte))
            curr_byte, count = 0, 0
    buffer_state[0], buffer_state[1] = curr_byte, count

def main():
    if len(sys.argv) < 2:
        print("Cach dung: py src/main.py compress | decompress")
        return

    mode = sys.argv[1]
    if not os.path.exists(DATA_DIR): os.makedirs(DATA_DIR)

    # === COMPRESS ===
    if mode == "compress":
        input_path = get_file_path("input.bmp")
        output_path = get_file_path("compressed.huf")
        
        print(f"Dang doc: {input_path}")
        try:
            img = read_bmp(input_path)
        except Exception as e:
            print(f"LOI: {e}"); return

        print("Dang thong ke & xay dung cay Huffman...")
        freq_map = {}
        for p in img.pixels: freq_map[p] = freq_map.get(p, 0) + 1
        
        root = build_tree(freq_map)
        codes = {}; generate_codes(root, "", codes)

        print(f"Dang ghi file nen...")
        with open(output_path, "wb") as out:
            out.write(struct.pack('<iii', img.width, img.height, len(freq_map)))
            for hex_val, freq in freq_map.items():
                out.write(struct.pack('<ii', hex_val, freq))
            
            buffer_state = [0, 0]
            for p in img.pixels:
                write_bits_to_buffer(codes[p], buffer_state, out)
            
            valid_bits = 8 if buffer_state[1] == 0 else buffer_state[1]
            if buffer_state[1] > 0:
                buffer_state[0] <<= (8 - buffer_state[1])
                out.write(struct.pack('B', buffer_state[0]))
            out.write(struct.pack('B', valid_bits))

        # --- TÍNH TỈ LỆ NÉN ---
        orig_size = os.path.getsize(input_path)
        comp_size = os.path.getsize(output_path)
        print("\n" + "="*30)
        print(f"Kich thuoc goc:   {orig_size:,} bytes")
        print(f"Kich thuoc nen:   {comp_size:,} bytes")
        if comp_size > 0:
            ratio = orig_size / comp_size
            saving = (1 - comp_size / orig_size) * 100
            print(f"Ti le nen:        1 : {ratio:.2f}")
            print(f"Dung luong giam:  {saving:.2f}%")
        print("="*30)
        print("--> NEN THANH CONG!")

    # === DECOMPRESS ===
    elif mode == "decompress":
        input_path = get_file_path("compressed.huf")
        output_path = get_file_path("output_decompressed.bmp")
        
        if not os.path.exists(input_path):
            print("Khong tim thay file nen!"); return

        print(f"Dang doc file nen: {input_path}")
        with open(input_path, "rb") as f:
            width, height, map_size = struct.unpack('<iii', f.read(12))
            freq_map = {}
            for _ in range(map_size):
                h, fr = struct.unpack('<ii', f.read(8))
                freq_map[h] = fr
            
            print("Dang tai tao cay Huffman...")
            root = build_tree(freq_map)
            
            # Đọc validBits ở cuối file
            curr_pos = f.tell(); f.seek(-1, 2)
            valid_bits = struct.unpack('B', f.read(1))[0]
            data_end = f.tell() - 1; f.seek(curr_pos)
            
            print("Dang giai ma pixel...")
            img = BMPImage(); img.width, img.height = width, height
            img.pixels = [0] * (width * height)
            
            compressed_data = f.read(data_end - curr_pos)
            curr, idx = root, 0
            
            for i, byte_val in enumerate(compressed_data):
                bits = valid_bits if (i == len(compressed_data) - 1) else 8
                for bit_pos in range(7, 7 - bits, -1):
                    bit = (byte_val >> bit_pos) & 1
                    curr = curr.right if bit else curr.left
                    if not curr.left and not curr.right:
                        if idx < len(img.pixels): img.pixels[idx] = curr.hex; idx += 1
                        curr = root

        print(f"Dang ghi anh: {output_path}")
        write_bmp(output_path, img)
        print("--> GIAI NEN THANH CONG!")

if __name__ == "__main__":
    main()