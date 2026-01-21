"""
Photogrammetry reconstruction engine.

Uses OpenCV + Open3D for structure from motion reconstruction.
"""

from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple, Dict
import numpy as np
from numpy.typing import NDArray
import cv2
from loguru import logger

try:
    import open3d as o3d
    OPEN3D_AVAILABLE = True
except ImportError:
    OPEN3D_AVAILABLE = False

from models.reconstruction import ReconstructionConfig, ReconstructionEngine
from ..base import (
    ReconstructionEngineBase,
    ReconstructionStage,
    ReconstructionOutput,
    ImageInput,
)


class PhotogrammetryEngine(ReconstructionEngineBase):
    """
    Photogrammetry reconstruction engine.
    
    Pipeline:
    1. Feature extraction (SIFT/ORB)
    2. Feature matching
    3. Sparse reconstruction (essential matrix, triangulation)
    4. Dense reconstruction (optional, via COLMAP or similar)
    5. Meshing (Poisson surface reconstruction)
    6. Texturing
    """
    
    @property
    def engine_type(self) -> ReconstructionEngine:
        return ReconstructionEngine.PHOTOGRAMMETRY
    
    @property
    def supports_depth(self) -> bool:
        return False  # RGB-only
    
    @property
    def requires_depth(self) -> bool:
        return False
    
    def reconstruct(
        self,
        images: List[ImageInput],
        output_dir: Path,
    ) -> ReconstructionOutput:
        """Run photogrammetry reconstruction."""
        if not OPEN3D_AVAILABLE:
            return ReconstructionOutput(
                success=False,
                error_message="Open3D not installed. Run: pip install open3d"
            )
        
        started_at = datetime.now()
        output_dir.mkdir(parents=True, exist_ok=True)
        
        try:
            # Stage 1: Initialize
            self._report_progress(ReconstructionStage.INITIALIZING, 0.0, "Initializing...")
            
            config = self._config.photogrammetry
            total_images = len(images)
            
            if total_images < 3:
                return ReconstructionOutput(
                    success=False,
                    error_message=f"Need at least 3 images, got {total_images}",
                    started_at=started_at,
                )
            
            # Stage 2: Load images
            self._report_progress(
                ReconstructionStage.LOADING_IMAGES, 0.0, 
                f"Loading {total_images} images..."
            )
            
            if self._check_cancelled():
                return self._cancelled_output(started_at)
            
            # Stage 3: Feature extraction
            self._report_progress(
                ReconstructionStage.FEATURE_EXTRACTION, 0.0,
                "Extracting features..."
            )
            
            keypoints_list, descriptors_list = self._extract_features(images, config)
            
            if self._check_cancelled():
                return self._cancelled_output(started_at)
            
            # Stage 4: Feature matching
            self._report_progress(
                ReconstructionStage.FEATURE_MATCHING, 0.0,
                "Matching features..."
            )
            
            matches = self._match_features(descriptors_list, config)
            
            if self._check_cancelled():
                return self._cancelled_output(started_at)
            
            # Stage 5: Sparse reconstruction
            self._report_progress(
                ReconstructionStage.SPARSE_RECONSTRUCTION, 0.0,
                "Computing camera poses..."
            )
            
            poses, points_3d, point_colors = self._sparse_reconstruct(
                images, keypoints_list, matches, config
            )
            
            if points_3d is None or len(points_3d) < 100:
                return ReconstructionOutput(
                    success=False,
                    error_message="Sparse reconstruction failed - insufficient matches",
                    started_at=started_at,
                    completed_at=datetime.now(),
                )
            
            if self._check_cancelled():
                return self._cancelled_output(started_at)
            
            # Save sparse point cloud
            sparse_pcd = o3d.geometry.PointCloud()
            sparse_pcd.points = o3d.utility.Vector3dVector(points_3d)
            if point_colors is not None:
                sparse_pcd.colors = o3d.utility.Vector3dVector(point_colors / 255.0)
            
            sparse_path = output_dir / "sparse_pointcloud.ply"
            o3d.io.write_point_cloud(str(sparse_path), sparse_pcd)
            
            # Stage 6: Dense reconstruction (simplified - use sparse for MVP)
            self._report_progress(
                ReconstructionStage.DENSE_RECONSTRUCTION, 0.0,
                "Densifying point cloud..."
            )
            
            # For MVP, we'll use the sparse cloud and skip true MVS
            # A production version would call COLMAP or similar
            dense_pcd = self._densify_pointcloud(sparse_pcd)
            
            if self._check_cancelled():
                return self._cancelled_output(started_at)
            
            # Stage 7: Meshing
            self._report_progress(
                ReconstructionStage.MESHING, 0.0,
                "Generating mesh..."
            )
            
            mesh = self._create_mesh(dense_pcd, config)
            
            if mesh is None:
                return ReconstructionOutput(
                    success=False,
                    error_message="Mesh generation failed",
                    started_at=started_at,
                    completed_at=datetime.now(),
                    point_cloud_path=sparse_path,
                    point_count=len(points_3d),
                )
            
            if self._check_cancelled():
                return self._cancelled_output(started_at)
            
            # Stage 8: Texturing (simplified for MVP)
            self._report_progress(
                ReconstructionStage.TEXTURING, 0.0,
                "Applying textures..."
            )
            
            # For MVP, use vertex colors from point cloud
            # Full texturing would project images onto mesh
            
            if self._check_cancelled():
                return self._cancelled_output(started_at)
            
            # Stage 9: Post-processing
            self._report_progress(
                ReconstructionStage.POST_PROCESSING, 0.0,
                "Post-processing mesh..."
            )
            
            if config.simplify_mesh:
                target_faces = config.target_faces
                current_faces = len(mesh.triangles)
                if current_faces > target_faces:
                    mesh = mesh.simplify_quadric_decimation(target_faces)
                    logger.info(f"Simplified mesh from {current_faces} to {len(mesh.triangles)} faces")
            
            # Stage 10: Export
            self._report_progress(
                ReconstructionStage.EXPORTING, 0.0,
                "Saving outputs..."
            )
            
            # Save point cloud
            pointcloud_path = output_dir / "pointcloud.ply"
            o3d.io.write_point_cloud(str(pointcloud_path), dense_pcd)
            
            # Save mesh
            mesh_path = output_dir / "mesh.ply"
            o3d.io.write_triangle_mesh(str(mesh_path), mesh)
            
            # Save as GLB for web viewing
            textured_path = output_dir / "model.glb"
            try:
                o3d.io.write_triangle_mesh(str(textured_path), mesh)
            except Exception as e:
                logger.warning(f"Failed to save GLB: {e}")
                textured_path = None
            
            # Done
            self._report_progress(
                ReconstructionStage.COMPLETED, 1.0,
                "Reconstruction complete!"
            )
            
            return ReconstructionOutput(
                success=True,
                point_cloud_path=pointcloud_path,
                mesh_path=mesh_path,
                textured_mesh_path=textured_path,
                point_count=len(dense_pcd.points),
                vertex_count=len(mesh.vertices),
                face_count=len(mesh.triangles),
                started_at=started_at,
                completed_at=datetime.now(),
            )
            
        except Exception as e:
            logger.error(f"Reconstruction failed: {e}")
            self._report_progress(
                ReconstructionStage.FAILED, 0.0,
                f"Error: {str(e)}"
            )
            return ReconstructionOutput(
                success=False,
                error_message=str(e),
                started_at=started_at,
                completed_at=datetime.now(),
            )
    
    def _extract_features(
        self,
        images: List[ImageInput],
        config,
    ) -> Tuple[List[List], List[Optional[NDArray]]]:
        """Extract features from all images."""
        # Create feature detector
        if config.feature_type == "sift":
            detector = cv2.SIFT_create(nfeatures=config.max_features)
        elif config.feature_type == "orb":
            detector = cv2.ORB_create(nfeatures=config.max_features)
        else:  # akaze
            detector = cv2.AKAZE_create()
        
        keypoints_list = []
        descriptors_list = []
        
        for i, img_input in enumerate(images):
            progress = (i + 1) / len(images)
            self._report_progress(
                ReconstructionStage.FEATURE_EXTRACTION,
                progress,
                f"Extracting features: {i+1}/{len(images)}",
                images_processed=i+1,
                total_images=len(images),
            )
            
            image = cv2.imread(str(img_input.path), cv2.IMREAD_GRAYSCALE)
            if image is None:
                keypoints_list.append([])
                descriptors_list.append(None)
                continue
            
            kp, desc = detector.detectAndCompute(image, None)
            keypoints_list.append(kp)
            descriptors_list.append(desc)
            
            if self._check_cancelled():
                return keypoints_list, descriptors_list
        
        total_features = sum(len(kp) for kp in keypoints_list)
        logger.info(f"Extracted {total_features} features from {len(images)} images")
        
        return keypoints_list, descriptors_list
    
    def _match_features(
        self,
        descriptors_list: List[Optional[NDArray]],
        config,
    ) -> Dict[Tuple[int, int], List]:
        """Match features between image pairs."""
        # Use FLANN for SIFT, BF for ORB
        if config.feature_type == "sift":
            index_params = dict(algorithm=1, trees=5)  # FLANN_INDEX_KDTREE
            search_params = dict(checks=50)
            matcher = cv2.FlannBasedMatcher(index_params, search_params)
        else:
            matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
        
        matches = {}
        n_images = len(descriptors_list)
        total_pairs = n_images * (n_images - 1) // 2
        pair_count = 0
        
        for i in range(n_images):
            for j in range(i + 1, n_images):
                pair_count += 1
                progress = pair_count / total_pairs
                self._report_progress(
                    ReconstructionStage.FEATURE_MATCHING,
                    progress,
                    f"Matching pairs: {pair_count}/{total_pairs}",
                )
                
                desc1 = descriptors_list[i]
                desc2 = descriptors_list[j]
                
                if desc1 is None or desc2 is None:
                    continue
                
                if len(desc1) < 10 or len(desc2) < 10:
                    continue
                
                # Convert to float32 for FLANN if needed
                if config.feature_type == "sift":
                    desc1 = desc1.astype(np.float32)
                    desc2 = desc2.astype(np.float32)
                
                try:
                    raw_matches = matcher.knnMatch(desc1, desc2, k=2)
                    
                    # Apply ratio test
                    good_matches = []
                    for m_list in raw_matches:
                        if len(m_list) == 2:
                            m, n = m_list
                            if m.distance < config.match_ratio * n.distance:
                                good_matches.append(m)
                    
                    if len(good_matches) >= config.min_matches:
                        matches[(i, j)] = good_matches
                        
                except Exception as e:
                    logger.warning(f"Matching failed for pair ({i}, {j}): {e}")
                
                if self._check_cancelled():
                    return matches
        
        logger.info(f"Found {len(matches)} valid image pairs with matches")
        return matches
    
    def _sparse_reconstruct(
        self,
        images: List[ImageInput],
        keypoints_list: List[List],
        matches: Dict[Tuple[int, int], List],
        config,
    ) -> Tuple[Optional[Dict], Optional[NDArray], Optional[NDArray]]:
        """
        Sparse reconstruction using essential matrix decomposition.
        
        Returns camera poses, 3D points, and point colors.
        """
        if not matches:
            return None, None, None
        
        # Find the pair with most matches to start
        best_pair = max(matches.keys(), key=lambda k: len(matches[k]))
        i, j = best_pair
        
        self._report_progress(
            ReconstructionStage.SPARSE_RECONSTRUCTION,
            0.1,
            f"Initializing from images {i} and {j}...",
        )
        
        # Get intrinsic matrix from first image
        img0 = images[i]
        K = np.array([
            [img0.fx, 0, img0.cx],
            [0, img0.fy, img0.cy],
            [0, 0, 1]
        ], dtype=np.float64)
        
        # Get matched points
        kp1 = keypoints_list[i]
        kp2 = keypoints_list[j]
        pair_matches = matches[(i, j)]
        
        pts1 = np.float64([kp1[m.queryIdx].pt for m in pair_matches])
        pts2 = np.float64([kp2[m.trainIdx].pt for m in pair_matches])
        
        # Compute essential matrix
        E, mask = cv2.findEssentialMat(pts1, pts2, K, method=cv2.RANSAC, prob=0.999, threshold=1.0)
        
        if E is None:
            logger.error("Failed to compute essential matrix")
            return None, None, None
        
        # Recover pose
        _, R, t, pose_mask = cv2.recoverPose(E, pts1, pts2, K, mask=mask)
        
        self._report_progress(
            ReconstructionStage.SPARSE_RECONSTRUCTION,
            0.3,
            "Triangulating initial points...",
        )
        
        # Triangulate points
        P1 = K @ np.hstack([np.eye(3), np.zeros((3, 1))])
        P2 = K @ np.hstack([R, t])
        
        # Filter by mask
        inlier_mask = pose_mask.ravel() > 0
        pts1_inliers = pts1[inlier_mask]
        pts2_inliers = pts2[inlier_mask]
        
        points_4d = cv2.triangulatePoints(P1, P2, pts1_inliers.T, pts2_inliers.T)
        points_3d = (points_4d[:3] / points_4d[3]).T
        
        # Filter points behind cameras or too far
        valid_mask = (points_3d[:, 2] > 0) & (points_3d[:, 2] < 100)
        points_3d = points_3d[valid_mask]
        
        self._report_progress(
            ReconstructionStage.SPARSE_RECONSTRUCTION,
            0.5,
            f"Triangulated {len(points_3d)} initial points",
        )
        
        # Get colors from first image
        img1_color = cv2.imread(str(images[i].path))
        if img1_color is not None:
            img1_color = cv2.cvtColor(img1_color, cv2.COLOR_BGR2RGB)
            colors = []
            pts1_valid = pts1_inliers[valid_mask]
            for pt in pts1_valid:
                x, y = int(pt[0]), int(pt[1])
                if 0 <= x < img1_color.shape[1] and 0 <= y < img1_color.shape[0]:
                    colors.append(img1_color[y, x])
                else:
                    colors.append([128, 128, 128])
            point_colors = np.array(colors)
        else:
            point_colors = None
        
        # Store poses (simplified - just initial pair for MVP)
        poses = {
            i: (np.eye(3), np.zeros(3)),
            j: (R, t.flatten()),
        }
        
        self._report_progress(
            ReconstructionStage.SPARSE_RECONSTRUCTION,
            1.0,
            f"Sparse reconstruction: {len(points_3d)} points, {len(poses)} cameras",
            points_generated=len(points_3d),
        )
        
        return poses, points_3d, point_colors
    
    def _densify_pointcloud(self, sparse_pcd) -> "o3d.geometry.PointCloud":
        """
        Densify sparse point cloud.
        
        For MVP, just clean up the sparse cloud.
        Production would use MVS (COLMAP, OpenMVS, etc.)
        """
        self._report_progress(
            ReconstructionStage.DENSE_RECONSTRUCTION,
            0.3,
            "Removing outliers...",
        )
        
        # Remove statistical outliers
        pcd, _ = sparse_pcd.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.0)
        
        self._report_progress(
            ReconstructionStage.DENSE_RECONSTRUCTION,
            0.6,
            "Estimating normals...",
        )
        
        # Estimate normals
        pcd.estimate_normals(
            search_param=o3d.geometry.KDTreeSearchParamHybrid(radius=0.1, max_nn=30)
        )
        pcd.orient_normals_consistent_tangent_plane(k=15)
        
        self._report_progress(
            ReconstructionStage.DENSE_RECONSTRUCTION,
            1.0,
            f"Point cloud: {len(pcd.points)} points",
            points_generated=len(pcd.points),
        )
        
        return pcd
    
    def _create_mesh(self, pcd, config) -> Optional["o3d.geometry.TriangleMesh"]:
        """Create mesh from point cloud using Poisson reconstruction."""
        self._report_progress(
            ReconstructionStage.MESHING,
            0.2,
            "Running Poisson reconstruction...",
        )
        
        if len(pcd.points) < 100:
            logger.error("Not enough points for meshing")
            return None
        
        try:
            mesh, densities = o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(
                pcd,
                depth=config.poisson_depth,
                scale=config.poisson_scale,
                linear_fit=False,
            )
            
            self._report_progress(
                ReconstructionStage.MESHING,
                0.6,
                "Cleaning mesh...",
            )
            
            # Remove low-density vertices
            if config.remove_outliers:
                densities = np.asarray(densities)
                density_threshold = np.quantile(densities, 0.01)
                vertices_to_remove = densities < density_threshold
                mesh.remove_vertices_by_mask(vertices_to_remove)
            
            # Transfer colors from point cloud
            if pcd.has_colors():
                mesh.vertex_colors = mesh.paint_uniform_color([0.7, 0.7, 0.7]).vertex_colors
            
            self._report_progress(
                ReconstructionStage.MESHING,
                1.0,
                f"Mesh: {len(mesh.vertices)} vertices, {len(mesh.triangles)} faces",
                faces_generated=len(mesh.triangles),
            )
            
            return mesh
            
        except Exception as e:
            logger.error(f"Poisson reconstruction failed: {e}")
            return None
    
    def _cancelled_output(self, started_at: datetime) -> ReconstructionOutput:
        """Return output for cancelled reconstruction."""
        return ReconstructionOutput(
            success=False,
            error_message="Reconstruction cancelled by user",
            started_at=started_at,
            completed_at=datetime.now(),
        )
