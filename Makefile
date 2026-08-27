.PHONY: data clean-data analysis all clean

all: data clean-data analysis

data:
	python src/download_data.py

clean-data:
	python src/clean.py

analysis:
	python src/analysis.py

clean:
	rm -f data/raw/*.csv data/processed/*.parquet reports/figures/*.png
