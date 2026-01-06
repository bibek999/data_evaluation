from Probe import Probe
from tqdm import tqdm
import numpy as np
from Contour import ContourType
import taichi as ti
import cv2
import open3d as o3d
import os
from joblib import Parallel, delayed
from ProgressReporter import ProgressReporter, StatusCallback, ProgressCallback

EPS = 0.0001

@ti.kernel
def carve(out_slice: ti.types.ndarray(dtype=ti.u8, ndim=3), probes_contours: ti.types.ndarray(dtype=ti.u8, ndim=3), row: int):
    num_slices = out_slice.shape[0]
    size = out_slice.shape[1]
    num_probes = probes_contours.shape[0]
    center = size / 2.0# if size % 2 == 0 else (size - 1) // 2
    for j,x,y in ti.ndrange(num_probes, size, size):
        table_rot = (360.0 / num_probes) * j * ti.math.pi / 180
        x_rot = int(ti.round((x - center) * ti.math.cos(table_rot) - (y - center) * ti.math.sin(table_rot)) + center)
        for i in ti.ndrange(num_slices):
            if x_rot >= 0 and x_rot < size and probes_contours[j, row+i, x_rot] == 0:
                out_slice[i, x, y] = 0
    # find contour 
    for i,x,y in ti.ndrange(num_slices, size, size):
        if out_slice[i, x, y] == 1:
            if out_slice[i, x-1, y] == 0 or out_slice[i, x+1, y] == 0 or out_slice[i, x, y-1] == 0 or out_slice[i, x, y+1] == 0:
                out_slice[i, x, y] = 2

class ProbeCarver:
    def __init__(self, probe: Probe):
        if not probe.is_rectified:
            raise Exception("Probe must be rectified before carving")
        self.probe = probe

    def set_parameters(self, threshold: int):
        self.threshold = threshold

    def slices(self, output_path, status_callback: StatusCallback, progress_callback: ProgressCallback):
        os.makedirs(output_path + "/slices", exist_ok=True)

        for element in ProgressReporter(self.probe.elements, desc="ProbeCarver::Computing contour images", progress_callback=progress_callback):
            element.convert_to_binary(self.threshold)
            contour = element.compute_contour(contour_type=ContourType.Filled)
            cv2.imwrite(output_path + "/slices/" + element.element_name + ".png", element.contour_image)
            
            # initialize 2xROWS np array
            nrows = element.image_binary.shape[0]
            a = np.zeros((nrows, 2), dtype=np.uint32)

            contour_rows = {}
            for i in range(contour.shape[0]):
                row = contour[i, 0, 1]
                x = contour[i, 0, 0]
                if row in contour_rows:
                    contour_rows[row].append(x)
                else:
                    contour_rows[row] = [x]
            
            for i in range(nrows):
                if i in contour_rows:
                    a[i, 0] = min(contour_rows[i])
                    a[i, 1] = max(contour_rows[i])
            
            np.savetxt(output_path + "/slices/" + element.element_name + ".csv", a, delimiter=",", fmt='%d')



    def create_point_cloud(self, output_path: str, status_callback: StatusCallback, progress_callback: ProgressCallback):


        if self.threshold is None:
            raise Exception("Threshold must be set before carving")

        for element in ProgressReporter(self.probe.elements, desc="ProbeCarver::Computing contour images", progress_callback=progress_callback):
            element.convert_to_binary(self.threshold)
            element.compute_contour(contour_type=ContourType.Filled)

        W = self.probe.elements[0].contour_image.shape[1]
        H = self.probe.elements[0].contour_image.shape[0]

        # add padding to the bounding rect of the contour
        r_x, r_y, r_w, r_h = self.probe.elements[0].rect
        padding = int(r_w * 0.05)
        r_x = max(r_x - padding, 0)
        r_y = max(r_y - padding, 0)
        r_w = min(r_w + 2*padding, W - r_x)
        r_h = min(r_h + padding, H - r_y)

        # crop contours with some padding
        probe_contours = np.array([np.zeros((r_h, r_w), dtype=np.uint8) for _ in self.probe.elements])
        for i,e in enumerate(self.probe.elements):
            probe_contours[i] = e.contour_image[r_y:r_y+r_h, r_x:r_x+r_w]
        
        # will hold vertices of specimen surface
        all_vertices = np.zeros((25000000, 3), dtype=np.float32)
        num_vertices = 0

        # processes a chunk of contour slices and returns the vertices
        def process_chunk(slices_chunk, row):
            vertices = np.argwhere(slices_chunk == 2)
            vertices[:,0] += row
            return vertices

        ti.init(arch=ti.gpu)
        # carving
        num_slices_per_chunk = 128
        num_jobs_per_chunk = 16
        num_slices_per_job = num_slices_per_chunk // num_jobs_per_chunk
        slices = np.ones((num_slices_per_chunk, r_w, r_w), dtype=np.uint8)
        for row in ProgressReporter(range(0, r_h, num_slices_per_chunk), desc="ProbeCarver::Carving", progress_callback=progress_callback):
            slices.fill(1)
            # carves contour slices in parallel
            carve(slices, probe_contours, row)
            # identifies contour coordinates in parallel
            vertices_per_job = Parallel(n_jobs=num_jobs_per_chunk)(delayed(process_chunk)(slices[i:i+num_slices_per_job], row+i) for i in range(0,num_slices_per_chunk,num_slices_per_job))
            # flattens vertices
            for vertices in vertices_per_job:
                all_vertices[num_vertices:num_vertices+vertices.shape[0]] = vertices
                num_vertices += vertices.shape[0]

        ti.reset()

        # status_callback("Saving ply...")
        path_ply = output_path + "/" + self.probe.name + '.ply'
        status_callback("Generating point cloud...")
        point_cloud = o3d.geometry.PointCloud()
        point_cloud.points = o3d.utility.Vector3dVector(all_vertices[0:num_vertices])
        # o3d.io.write_point_cloud(path_ply, point_cloud)


        status_callback("Sampling down point cloud...")
        b = point_cloud.voxel_down_sample(10)
        status_callback("Estimating normals...")
        b.estimate_normals()
        status_callback("Orienting normals...")
        b.orient_normals_consistent_tangent_plane(10)
        status_callback("Generating mesh...")
        mesh, _ = o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(b)
        o3d.io.write_triangle_mesh(path_ply, mesh)

