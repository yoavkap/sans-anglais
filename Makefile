.PHONY: font test typing www dev data train
font: ; packages/font/build.py
test: ; packages/tests/everyday.py && packages/tests/safari.py
typing: ; node packages/tests/typing.mjs 9391 http://127.0.0.1:4321/ /tmp/typing.png
www: ; node apps/www/build.mjs
dev: ; cd apps/www && npm run dev
train: ; packages/training/train.py && packages/training/keep.py data/model.json.gz data/kept.json.gz && packages/training/refine.py data/kept.json.gz languages/fr/model.json.gz
data: data/fast_align/bin/atools
	packages/training/convert_teacher.py
	packages/training/corpus.py
	packages/training/fragments.py
	for n in words prefix a; do DEV=mps packages/training/teach.py data/$$n.en data/$$n.fr 1; done
	DEV=mps packages/training/teach.py packages/tests/everyday.en data/everyday.fr 1
	DEV=mps packages/training/teach.py packages/tests/holdout.en data/holdout.fr 1
	DEV=mps packages/training/teach.py data/dev.en data/dev.mps.fr 1
	packages/training/align.py full 6
data/fast_align/bin/atools:
	mkdir -p data && cd data && git clone --depth 1 https://github.com/clab/fast_align.git && cd fast_align && mkdir -p bin && c++ -std=c++11 -O3 -I. src/fast_align.cc src/ttables.cc -o bin/fast_align && c++ -std=c++11 -O3 -I. src/alignment_io.cc src/atools.cc -o bin/atools
