import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from edge_silence import trim_nonloop_edges
class EdgeSilence(unittest.TestCase):
    def test_both_edges(self):
        rate=1000; ch=2; q=[0,32]; a=[33,-1]
        signal=q*1200+a*200+q*1400+a*100+q*1000
        out,l,t=trim_nonloop_edges(signal,ch,rate)
        self.assertEqual((l,t),(700,500))
        self.assertEqual(out,q*500+a*200+q*1400+a*100+q*500)
    def test_short_edges(self):
        v=[32]*999+[33]+[-32]*999
        self.assertEqual(trim_nonloop_edges(v,1,1000),(v,0,0))
    def test_stereo_activity(self):
        v=[0,33]*1000+[0,0]*1000+[0,-33]*1000
        self.assertEqual(trim_nonloop_edges(v,2,1000),(v,0,0))
    def test_all_silent_preserved(self):
        v=[-32,32]*4000
        self.assertEqual(trim_nonloop_edges(v,2,1000),(v,0,0))
    def test_exact_one_second_threshold(self):
        v=[-32]*1000+[-33]+[32]*1000
        self.assertEqual(trim_nonloop_edges(v,1,1000),([-32]*500+[-33]+[32]*500,500,500))
    def test_odd_rate(self):
        v=[0]*1001+[33]+[0]*1001
        self.assertEqual(trim_nonloop_edges(v,1,1001),([0]*501+[33]+[0]*501,500,500))
    def test_bad_geometry(self):
        with self.assertRaises(ValueError):trim_nonloop_edges([0],2,1000)
if __name__=='__main__':unittest.main()
