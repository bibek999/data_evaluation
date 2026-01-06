import numpy as np

def transform_line(m: float, b: float, mat: np.ndarray):
    p1 = np.array([b, 0])
    p2 = np.array([m+b, 1])
    p1 = np.append(p1, 1)
    p2 = np.append(p2, 1)
    p1_rot = np.dot(mat, p1)
    p2_rot = np.dot(mat, p2)
    m_rot = (p2_rot[0] - p1_rot[0]) / (p2_rot[1] - p1_rot[1])
    b_rot = p1_rot[0] - m_rot * p1_rot[1]
    return m_rot, b_rot


# disk shape structuring element (opencv's getStructuringElement is broken)
def disk_kernel(kernel_size):
    kernel = np.zeros((kernel_size, kernel_size), np.uint8)
    center = kernel_size // 2
    for i in range(kernel_size):
        for j in range(kernel_size):
            x, y = j - center, i - center
            if x**2 + y**2 < (kernel_size / 2)**2:
                kernel[i, j] = 1
    return kernel