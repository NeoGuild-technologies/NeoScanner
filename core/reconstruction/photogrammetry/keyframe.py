"""
Keyframe selection for photogrammetry.

Selects the best frames from a video/image sequence for reconstruction.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple
import numpy as np
from numpy.typing import NDArray
import cv2
from loguru import logger


@dataclass
class KeyframeResult:
    """Result of keyframe analysis for a single frame."""
    frame_index: int
    path: Path
    
    # Quality metrics
    sharpness: float  # Laplacian variance (higher = sharper)
    brightness: float  # Mean brightness 0-255
    contrast: float  # Standard deviation of intensity
    
    # Feature count (if computed)
    feature_count: int = 0
    
    # Selection status
    selected: bool = False
    selection_reason: str = ""
    
    @property
    def quality_score(self) -> float:
        """Combined quality score (higher = better)."""
        # Normalize components
        sharpness_norm = min(self.sharpness / 500.0, 1.0)  # 500 = very sharp
        brightness_norm = 1.0 - abs(self.brightness - 127.5) / 127.5  # Prefer mid-range
        contrast_norm = min(self.contrast / 60.0, 1.0)  # 60 = good contrast
        
        # Weighted combination
        return (
            0.5 * sharpness_norm +
            0.2 * brightness_norm +
            0.3 * contrast_norm
        )


class KeyframeSelector:
    """
    Intelligent keyframe selection for photogrammetry.
    
    Selects frames based on:
    - Image quality (sharpness, exposure, contrast)
    - Temporal spacing (avoid redundant frames)
    - Feature coverage (ensure good feature distribution)
    """
    
    def __init__(
        self,
        min_sharpness: float = 100.0,
        min_spacing_frames: int = 5,
        max_frames: int = 100,
        target_frames: Optional[int] = None,
    ):
        """
        Initialize keyframe selector.
        
        Args:
            min_sharpness: Minimum sharpness threshold
            min_spacing_frames: Minimum frames between keyframes
            max_frames: Maximum keyframes to select
            target_frames: Target number of keyframes (None = auto)
        """
        self.min_sharpness = min_sharpness
        self.min_spacing_frames = min_spacing_frames
        self.max_frames = max_frames
        self.target_frames = target_frames
    
    def analyze_frame(self, image: NDArray[np.uint8], frame_index: int, path: Path) -> KeyframeResult:
        """
        Analyze a single frame for keyframe quality.
        
        Args:
            image: BGR or RGB image array
            frame_index: Frame number in sequence
            path: Path to image file
            
        Returns:
            KeyframeResult with quality metrics
        """
        # Convert to grayscale if needed
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
        
        # Calculate sharpness (Laplacian variance)
        laplacian = cv2.Laplacian(gray, cv2.CV_64F)
        sharpness = laplacian.var()
        
        # Calculate brightness and contrast
        brightness = float(np.mean(gray))
        contrast = float(np.std(gray))
        
        return KeyframeResult(
            frame_index=frame_index,
            path=path,
            sharpness=sharpness,
            brightness=brightness,
            contrast=contrast,
        )
    
    def analyze_frames(
        self,
        image_paths: List[Path],
        progress_callback: Optional[callable] = None,
    ) -> List[KeyframeResult]:
        """
        Analyze all frames in a sequence.
        
        Args:
            image_paths: List of image file paths
            progress_callback: Optional callback(current, total)
            
        Returns:
            List of KeyframeResult for each frame
        """
        results = []
        total = len(image_paths)
        
        for i, path in enumerate(image_paths):
            try:
                image = cv2.imread(str(path))
                if image is not None:
                    result = self.analyze_frame(image, i, path)
                    results.append(result)
                else:
                    logger.warning(f"Failed to load image: {path}")
            except Exception as e:
                logger.warning(f"Error analyzing frame {i}: {e}")
            
            if progress_callback:
                progress_callback(i + 1, total)
        
        return results
    
    def select_keyframes(
        self,
        results: List[KeyframeResult],
        compute_features: bool = False,
    ) -> List[KeyframeResult]:
        """
        Select keyframes from analyzed results.
        
        Args:
            results: List of KeyframeResult from analyze_frames
            compute_features: Whether to compute feature counts
            
        Returns:
            List of selected KeyframeResult (selected=True)
        """
        if not results:
            return []
        
        # Filter by minimum sharpness
        candidates = [r for r in results if r.sharpness >= self.min_sharpness]
        
        if not candidates:
            # Fall back to top 50% by sharpness if threshold too strict
            sorted_by_sharpness = sorted(results, key=lambda r: r.sharpness, reverse=True)
            candidates = sorted_by_sharpness[:len(results) // 2]
            logger.warning(
                f"No frames met sharpness threshold {self.min_sharpness}, "
                f"using top {len(candidates)} frames"
            )
        
        # Sort by frame index
        candidates.sort(key=lambda r: r.frame_index)
        
        # Select with minimum spacing
        selected = []
        last_selected_idx = -self.min_spacing_frames
        
        # First pass: select by spacing and quality
        for result in candidates:
            if result.frame_index - last_selected_idx >= self.min_spacing_frames:
                result.selected = True
                result.selection_reason = "spacing_and_quality"
                selected.append(result)
                last_selected_idx = result.frame_index
                
                if len(selected) >= self.max_frames:
                    break
        
        # If we have a target and selected too few, reduce spacing requirement
        if self.target_frames and len(selected) < self.target_frames:
            additional_needed = self.target_frames - len(selected)
            selected_indices = {r.frame_index for r in selected}
            
            # Sort remaining by quality
            remaining = [r for r in candidates if r.frame_index not in selected_indices]
            remaining.sort(key=lambda r: r.quality_score, reverse=True)
            
            for result in remaining[:additional_needed]:
                result.selected = True
                result.selection_reason = "quality_fill"
                selected.append(result)
        
        # If we have too many, keep the best quality ones
        if len(selected) > self.max_frames:
            selected.sort(key=lambda r: r.quality_score, reverse=True)
            for r in selected[self.max_frames:]:
                r.selected = False
            selected = selected[:self.max_frames]
        
        # Sort final selection by frame index
        selected.sort(key=lambda r: r.frame_index)
        
        # Optionally compute feature counts
        if compute_features:
            self._compute_features(selected)
        
        logger.info(f"Selected {len(selected)} keyframes from {len(results)} total frames")
        return selected
    
    def _compute_features(self, keyframes: List[KeyframeResult]) -> None:
        """Compute feature counts for selected keyframes."""
        # Use ORB for fast feature detection
        orb = cv2.ORB_create(nfeatures=2000)
        
        for kf in keyframes:
            try:
                image = cv2.imread(str(kf.path), cv2.IMREAD_GRAYSCALE)
                if image is not None:
                    keypoints = orb.detect(image, None)
                    kf.feature_count = len(keypoints)
            except Exception as e:
                logger.warning(f"Error computing features for frame {kf.frame_index}: {e}")
    
    def select_from_paths(
        self,
        image_paths: List[Path],
        progress_callback: Optional[callable] = None,
    ) -> List[KeyframeResult]:
        """
        Convenience method to analyze and select in one call.
        
        Args:
            image_paths: List of image file paths
            progress_callback: Optional callback(current, total)
            
        Returns:
            List of selected KeyframeResult
        """
        results = self.analyze_frames(image_paths, progress_callback)
        return self.select_keyframes(results)


def estimate_overlap(
    image1: NDArray[np.uint8],
    image2: NDArray[np.uint8],
    max_features: int = 500,
) -> Tuple[float, int]:
    """
    Estimate visual overlap between two images using feature matching.
    
    Args:
        image1: First image (BGR or grayscale)
        image2: Second image (BGR or grayscale)
        max_features: Maximum features to detect
        
    Returns:
        Tuple of (overlap_ratio, num_matches)
    """
    # Convert to grayscale
    if len(image1.shape) == 3:
        gray1 = cv2.cvtColor(image1, cv2.COLOR_BGR2GRAY)
    else:
        gray1 = image1
    
    if len(image2.shape) == 3:
        gray2 = cv2.cvtColor(image2, cv2.COLOR_BGR2GRAY)
    else:
        gray2 = image2
    
    # Detect ORB features
    orb = cv2.ORB_create(nfeatures=max_features)
    kp1, desc1 = orb.detectAndCompute(gray1, None)
    kp2, desc2 = orb.detectAndCompute(gray2, None)
    
    if desc1 is None or desc2 is None or len(kp1) < 10 or len(kp2) < 10:
        return 0.0, 0
    
    # Match features
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches = bf.match(desc1, desc2)
    
    # Calculate overlap ratio
    num_matches = len(matches)
    overlap = num_matches / min(len(kp1), len(kp2))
    
    return overlap, num_matches
