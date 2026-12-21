import csv
import sys


def scores(rows, index, threshold):
    tp = fp = fn = 0
    for row in rows:
        actual = int(row[index])
        hit = row[index + 2] >= threshold
        tp += actual and hit
        fp += not actual and hit
        fn += actual and not hit
    return tp, fp, fn, round(2*tp/max(1, 2*tp+fp+fn), 5)


if __name__ == "__main__":
    for file in sys.argv[1:]:
        with open(file) as f:
            reader = csv.reader(f)
            next(reader)
            rows = [list(map(float,r)) for r in reader]
        print(file,len(rows))
        for k in range(2):
            for n in range(25,56,5):
                print(k,n,scores(rows,k,n/100))
