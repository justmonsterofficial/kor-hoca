import sys, tempfile, unittest, json, subprocess
from pathlib import Path
import cv2
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "skills" / "kor-hoca" / "scripts"))
from compare_views import normalize_mask, compare_masks, segment_foreground

class SilhouetteTests(unittest.TestCase):
    def shape(self, dx=0, scale=1.0):
        m=np.zeros((256,256),np.uint8)
        pts=np.array([[80,190],[80,105],[128,55],[176,105],[176,190]],np.int32)
        pts=(pts-128)*scale+128
        pts[:,0]+=dx
        cv2.fillPoly(m,[pts.astype(np.int32)],255)
        return normalize_mask(m)
    def test_identical_masks_score_high(self):
        m=self.shape(); metrics=compare_masks(m,m.copy())
        self.assertGreater(metrics["similarity_score"],99)
        self.assertLess(metrics["chamfer_distance_px"],0.1)
        self.assertGreater(metrics["bbox_aspect_similarity"],.99)
    def test_missing_major_part_is_worse(self):
        a=self.shape(); b=np.zeros((256,256),np.uint8)
        cv2.rectangle(b,(80,105),(176,190),255,-1)
        b=normalize_mask(b)
        self.assertLess(compare_masks(a,b)["similarity_score"],compare_masks(a,a)["similarity_score"])
    def test_scale_difference_changes_area_metric(self):
        a=self.shape(); b=self.shape(scale=.75)
        self.assertNotAlmostEqual(compare_masks(a,b)["foreground_area_ratio"],1.0,places=2)
    def test_segmentation_from_alpha(self):
        im=np.zeros((100,100,4),np.uint8); im[20:80,30:70,:3]=100; im[20:80,30:70,3]=255
        mask,info=segment_foreground(im)
        self.assertEqual(info["method"],"alpha")
        self.assertGreater(np.count_nonzero(mask),0)
    def test_empty_mask_rejected(self):
        with self.assertRaises(ValueError): normalize_mask(np.zeros((20,20),np.uint8))

if __name__=="__main__": unittest.main()
