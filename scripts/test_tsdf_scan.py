#!/usr/bin/env python3
"""
Test script for TSDF reconstruction with camera.

This script runs a complete scan session with TSDF mesh reconstruction
and saves both the point cloud and mesh to files.

Usage:
    PYTHONPATH=. python scripts/test_tsdf_scan.py [--duration SECONDS] [--output DIR]
"""

import argparse
import sys
import time
from pathlib import Path
from datetime import datetime

from core.scanning import ScanSession, ScanConfig, ScanState
from core.tracking.types import TrackedFrame, KeyframeData

# Configure logging
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(name)s - %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description="Test TSDF reconstruction with camera")
    parser.add_argument("--duration", type=float, default=10.0, help="Scan duration in seconds")
    parser.add_argument("--output", type=str, default=None, help="Output directory")
    parser.add_argument("--voxel-size", type=float, default=0.005, help="TSDF voxel size (meters)")
    parser.add_argument("--no-tsdf", action="store_true", help="Disable TSDF reconstruction")
    parser.add_argument("--extract-interval", type=int, default=0, help="Extract mesh every N frames (0=end only)")
    args = parser.parse_args()
    
    # Set up output directory
    if args.output:
        output_dir = Path(args.output)
    else:
        output_dir = Path.home() / "NeoScanner" / "test_scans" / datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    logger.info(f"Output directory: {output_dir}")
    logger.info(f"Scan duration: {args.duration}s")
    logger.info(f"TSDF enabled: {not args.no_tsdf}")
    logger.info(f"TSDF voxel size: {args.voxel_size}m")
    
    # Create scan config
    config = ScanConfig(
        use_slam=True,
        capture_depth=True,
        voxel_size=0.005,
        depth_min=0.1,
        depth_max=3.0,
        min_keyframe_distance=0.02,
        keyframe_every_nth_frame=4,
        # TSDF settings
        enable_tsdf=not args.no_tsdf,
        tsdf_voxel_size=args.voxel_size,
        tsdf_sdf_trunc=args.voxel_size * 8,
        tsdf_integrate_every_n_frames=1,
        # Output
        output_dir=output_dir,
        save_point_clouds=True,
        save_mesh=True,
    )
    
    # Frame/keyframe counters
    frame_count = [0]
    keyframe_count = [0]
    last_report_time = [time.time()]
    
    def on_frame(frame: TrackedFrame):
        frame_count[0] += 1
        
        # Periodic status report
        now = time.time()
        if now - last_report_time[0] >= 2.0:
            last_report_time[0] = now
            status = "tracking" if frame.has_pose else "lost"
            pos = ""
            if frame.pose:
                p = frame.pose.position
                pos = f" @ ({p[0]:.2f}, {p[1]:.2f}, {p[2]:.2f})"
            logger.info(f"Frame {frame_count[0]}: {status}{pos}")
    
    def on_keyframe(keyframe: KeyframeData):
        keyframe_count[0] += 1
        pts = keyframe.point_count
        logger.info(f"Keyframe {keyframe.id}: {pts} points")
    
    def on_state_change(state: ScanState):
        logger.info(f"State changed: {state.value}")
    
    # Create session
    logger.info("Creating scan session...")
    session = ScanSession(config=config)
    session.on_frame = on_frame
    session.on_keyframe = on_keyframe
    session.on_state_change = on_state_change
    
    # Start scanning
    logger.info("Starting scan...")
    if not session.start():
        logger.error("Failed to start scan session")
        return 1
    
    logger.info(f"Scanning for {args.duration} seconds...")
    logger.info("Move the camera around to scan the scene!")
    logger.info("-" * 50)
    
    # Run for specified duration
    start_time = time.time()
    try:
        while time.time() - start_time < args.duration:
            time.sleep(0.1)
            
            # Optional: extract mesh periodically
            if (
                args.extract_interval > 0
                and frame_count[0] > 0
                and frame_count[0] % args.extract_interval == 0
            ):
                if session.tsdf_enabled:
                    mesh = session.extract_mesh()
                    if mesh:
                        logger.info(f"Periodic mesh: {len(mesh.vertices)} vertices")
    
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    
    # Stop scanning
    logger.info("-" * 50)
    logger.info("Stopping scan...")
    session.stop()
    
    # Print results
    stats = session.stats
    logger.info("=" * 50)
    logger.info("SCAN RESULTS")
    logger.info("=" * 50)
    logger.info(f"Duration: {stats.duration_seconds:.1f}s")
    logger.info(f"Total frames: {stats.total_frames}")
    logger.info(f"Tracked frames: {stats.tracked_frames}")
    logger.info(f"Keyframes: {stats.keyframes}")
    logger.info(f"Frame rate: {stats.frame_rate:.1f} FPS")
    logger.info(f"Tracking success: {stats.tracking_success_rate * 100:.1f}%")
    logger.info(f"Point cloud: {stats.total_points} points")
    
    if not args.no_tsdf:
        logger.info("-" * 50)
        logger.info("TSDF RECONSTRUCTION")
        logger.info(f"Frames integrated: {stats.tsdf_frames_integrated}")
        logger.info(f"Mesh vertices: {stats.mesh_vertices}")
        logger.info(f"Mesh triangles: {stats.mesh_triangles}")
    
    if stats.bounds_min and stats.bounds_max:
        size = [
            stats.bounds_max[0] - stats.bounds_min[0],
            stats.bounds_max[1] - stats.bounds_min[1],
            stats.bounds_max[2] - stats.bounds_min[2],
        ]
        logger.info("-" * 50)
        logger.info("SCAN BOUNDS")
        logger.info(f"Min: ({stats.bounds_min[0]:.2f}, {stats.bounds_min[1]:.2f}, {stats.bounds_min[2]:.2f})")
        logger.info(f"Max: ({stats.bounds_max[0]:.2f}, {stats.bounds_max[1]:.2f}, {stats.bounds_max[2]:.2f})")
        logger.info(f"Size: {size[0]:.2f}m x {size[1]:.2f}m x {size[2]:.2f}m")
    
    logger.info("=" * 50)
    logger.info("OUTPUT FILES")
    logger.info(f"Point cloud: {output_dir / 'scan.ply'}")
    if not args.no_tsdf and stats.mesh_vertices > 0:
        logger.info(f"Mesh: {output_dir / 'scan_mesh.ply'}")
    logger.info(f"Metadata: {output_dir / 'scan_metadata.json'}")
    logger.info("=" * 50)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
