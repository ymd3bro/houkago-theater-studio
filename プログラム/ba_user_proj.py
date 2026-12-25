# job.py と、その子プロセス（コマを描く係）が読み込む「台本モジュール」。
#   環境変数 BA_PROJ の台本（JSON）から、エンジンの台本を組み立てる。制作データ\ショート の s01.py などと同じ役目。
import os, proj
P = proj.load(os.environ['BA_PROJ'])
S, MARKS, WARNS = proj.build(P)
proj.attach_thumb(S, P)
KEY, OUT, tl, frame = S.export()
CRF = int(P.get('crf') or 20)
