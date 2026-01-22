#!/usr/bin/env python3
"""
Test script for ScanSession with OAK-D camera.

Runs a complete scanning session, accumulates point cloud,
and saves the result.

Run with OAK-D camera connected:
    python scripts/test_scan_session.py
"""

import sys
import time
import logging
import tempfile
from pathlib import Path

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


def main():
    from core.scanning import ScanSession, ScanConfig, ScanState
    
    # Create output directory
    output_dir = Path(tempfile.mkdtemp(prefix="neoscanner_test_"))
    logger.info(f"Output directory: {output_dir}")
    
    # Configure scan
    config = ScanConfig(
        use_slam=True,
        capture_depth=True,
        voxel_size=0.005,  # 5mm voxels
        depth_min=0.2,
        depth_max=2.0,
        min_keyframe_distance=0.03,  # 3cm between keyframes
        output_dir=output_dir,
        save_point_clouds=True,
    )
    
    # Create session
    logger.info("Creating ScanSession...")
    session = ScanSession(config=config)
    
    # Set up callbacks
    frame_count = [0]
    keyframe_count = [0]
    
    def on_state(state: ScanState):
        logger.info(f"State changed: {state.value}")
    
    def on_frame(frame):
        frame_count[0] += 1
        if frame_count[0] % 30 == 0:
            pos = frame.pose.position if frame.pose else [0, 0, 0]
            logger.info(
                f"Frame {frame_count[0]}: "
                f"pos=({pos[0]:.3f}, {pos[1]:.3f}, {pos[2]:.3f})"
            )
    
    def on_keyframe(kf):
        keyframe_count[0] += 1
        logger.info(
            f"Keyframe {kf.id}: {kf.point_count} points, "
            f"total accumulated: {session.point_count}"
        )
    
    def on_stats(stats):
        logger.info(
            f"Stats update: {stats.keyframes} keyframes, "
            f"{stats.points_after_filter} points"
        )
    
    session.on_state_change = on_state
    session.on_frame = on_frame
    session.on_keyframe = on_keyframe
    session.on_stats_update = on_stats
    
    # Start scanning
    logger.info("Starting scan (connect OAK-D camera)...")
    logger.info("Move camera slowly around an object...")
    logger.info("Press Ctrl+C to stop")
    
    if not session.start():
        logger.error("Failed to start scan session!")
        return 1
    
    try:
        start_time = time.time()
        scan_duration = 30  # seconds
        
        while session.is_scanning and (time.time() - start_time) < scan_duration:
            time.sleep(0.1)
            
            # Print progress every 5 seconds
            elapsed = time.time() - start_time
            if int(elapsed) % 5 == 0 and int(elapsed) > 0:
                stats = session.stats
                logger.info(
                    f"[{int(elapsed)}s] "
                    f"Frames: {stats.total_frames}, "
                    f"Keyframes: {stats.keyframes}, "
                    f"Points: {session.point_count}"
                )
                time.sleep(0.1)  # Avoid duplicate logs
        
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    
    # Stop scanning
    logger.info("Stopping scan session...")
    session.stop()
    
    # Print final stats
    stats = session.stats
    logger.info("=" * 60)
    logger.info("Scan Complete!")
    logger.info(f"  Duration: {stats.duration_seconds:.1f}s")
    logger.info(f"  Total frames: {stats.total_frames}")
    logger.info(f"  Tracked frames: {stats.tracked_frames}")
    logger.info(f"  Keyframes: {stats.keyframes}")
    logger.info(f"  Points (raw): {stats.total_points}")
    logger.info(f"  Points (filtered): {stats.points_after_filter}")
    logger.info(f"  Frame rate: {stats.frame_rate:.1f} FPS")
    logger.info(f"  Tracking success: {stats.tracking_success_rate*100:.1f}%")
    
    if stats.bounds_min and stats.bounds_max:
        size = [
            stats.bounds_max[i] - stats.bounds_min[i]
            for i in range(3)
        ]
        logger.info(f"  Scan volume: {size[0]:.2f}m x {size[1]:.2f}m x {size[2]:.2f}m")
    
    logger.info("=" * 60)
    logger.info(f"Output saved to: {output_dir}")
    logger.info(f"  - scan.ply ({session.point_count} points)")
    logger.info(f"  - scan_metadata.json")
    
    # Visualize if Open3D visualization available
    try:
        import open3d as o3d
        cloud = session.get_open3d_cloud()
        if len(cloud.points) > 0:
            logger.info("Opening 3D viewer (close window to exit)...")
            o3d.visualization.draw_geometries(
                [cloud],
                window_name="NeoScanner - Scan Result",
                width=1280,
                height=720,
            )
    except Exception as e:
        logger.warning(f"Could not open viewer: {e}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
