#!/usr/bin/env python3
"""
Test script for Spectacular AI pipeline integration.

Run with OAK-D camera connected:
    python scripts/test_spectacular.py
"""

import sys
import time
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


def main():
    # Check if Spectacular AI is available
    from core.tracking.spectacular import SPECTACULAR_AVAILABLE
    
    if not SPECTACULAR_AVAILABLE:
        logger.error("Spectacular AI SDK not available!")
        logger.error("Install with: pip install spectacularAI[full]")
        return 1
    
    logger.info("Spectacular AI SDK is available")
    
    from core.tracking.spectacular import SpectacularPipeline
    from core.tracking.types import TrackingStatus
    
    # Create pipeline
    logger.info("Creating SpectacularPipeline...")
    pipeline = SpectacularPipeline(
        use_slam=True,
        use_depth=True,
    )
    
    # Track statistics
    frame_count = 0
    pose_count = 0
    keyframe_count = 0
    
    def on_frame(frame):
        nonlocal frame_count
        frame_count += 1
        if frame_count % 30 == 0:
            pos = frame.pose.position if frame.pose else [0, 0, 0]
            logger.info(
                f"Frame {frame.frame_index}: "
                f"pos=({pos[0]:.3f}, {pos[1]:.3f}, {pos[2]:.3f}), "
                f"has_depth={frame.has_depth}"
            )
    
    def on_pose(pose):
        nonlocal pose_count
        pose_count += 1
    
    def on_keyframe(kf):
        nonlocal keyframe_count
        keyframe_count += 1
        logger.info(
            f"Keyframe {kf.id}: points={kf.point_count}"
        )
    
    # Set callbacks
    pipeline.set_frame_callback(on_frame)
    pipeline.set_pose_callback(on_pose)
    pipeline.set_keyframe_callback(on_keyframe)
    
    # Start pipeline
    logger.info("Starting pipeline (connect OAK-D camera)...")
    if not pipeline.start():
        logger.error("Failed to start pipeline!")
        return 1
    
    logger.info("Pipeline started! Move camera around to track...")
    logger.info("Press Ctrl+C to stop")
    
    try:
        start_time = time.time()
        while True:
            time.sleep(0.1)
            
            # Print status every 5 seconds
            elapsed = time.time() - start_time
            if int(elapsed) % 5 == 0 and int(elapsed) > 0:
                status = pipeline.status
                logger.info(
                    f"Status: {status.value}, "
                    f"frames={frame_count}, "
                    f"poses={pose_count}, "
                    f"keyframes={keyframe_count}"
                )
                time.sleep(0.1)  # Avoid duplicate logs
            
            # Stop after 60 seconds
            if elapsed > 60:
                logger.info("Test duration complete")
                break
                
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    
    # Stop and cleanup
    logger.info("Stopping pipeline...")
    pipeline.stop()
    
    # Print summary
    elapsed = time.time() - start_time
    logger.info("=" * 50)
    logger.info("Test Summary:")
    logger.info(f"  Duration: {elapsed:.1f}s")
    logger.info(f"  Frames: {frame_count}")
    logger.info(f"  Poses: {pose_count}")
    logger.info(f"  Keyframes: {keyframe_count}")
    logger.info(f"  Frame rate: {frame_count/elapsed:.1f} FPS")
    logger.info("=" * 50)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
