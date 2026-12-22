"""Select whole rows by F1 within each protocol, with no pooling of maxima."""
import csv
from pathlib import Path
import json
import xlsxwriter

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT/'dist'
RESULTS = ROOT/'docs/results'


def read(name):
    with (RESULTS/name).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def best(rows, key):
    selected = {}
    for row in rows:
        name = row[key]
        if name not in selected or float(row['F1']) > float(selected[name]['F1']):
            selected[name] = row
    return selected.values()


def webcam():
    groups = [('Nhắm mắt kéo dài','Webcam60/20261222-080603-273899'),
              ('Ngáp mô phỏng','NgapQuay60/*'),
              ('Quay hoặc cúi đầu kéo dài','HuongDau*/*'),
              ('Quay đầu qua lại','NgapQuay60/*'),
              ('Quay đầu qua lại','QuayLai30/*')]
    for name,pattern in groups:
        for file in sorted(DIST.glob(pattern+'/phien.json')):
            session = json.loads(file.read_text(encoding='utf8'))
            rows = [r for r in session['rows'] if r.get('hanh_vi',name)==name]
            size = 30 if name in ('Ngáp mô phỏng','Quay đầu qua lại') else 60
            if len(rows)!=size or sum(r['du_kien'] for r in rows)!=size//2:
                continue
            tp,fp,fn,tn = [sum((bool(r['du_kien']),bool(r['so_bao']))==pair for r in rows)
                           for pair in [(1,1),(0,1),(1,0),(0,0)]]
            yield {'Hành vi':name,'Phiên':file.parent.name,'Lượt':size,'TP':tp,'FP':fp,'FN':fn,'TN':tn,
                   'Precision':tp/(tp+fp) if tp+fp else None,'Recall':tp/(tp+fn),
                   'F1':2*tp/(2*tp+fp+fn),'Accuracy':(tp+tn)/size,'Báo nhầm':fp/(fp+tn),
                   'Bỏ sót':fn/(tp+fn)}


def export():
    live = list(best(webcam(),'Hành vi'))
    if len(live)!=4:
        raise ValueError('Cần đủ bốn nhóm webcam để cập nhật báo cáo.')
    actions = [r for r in read('actions-116.csv') if r['model']=='ONNX' and r['split']=='test']
    images = [{'Hành vi':r['action'],'px':int(r['size']),'Ngưỡng':float(r['threshold']),
               'Ảnh':int(r['images']), **{k:int(r[k]) for k in ['TP','FP','FN']},
               **{k:float(r[k]) for k in ['precision','recall','F1']}} for r in best(actions,'action')]
    boxes = [{'Lớp':r['class'],'px':int(r['input_px']),
              **{k:float(r[k]) for k in ['precision','recall','F1','mAP50','mAP50-95']}}
             for r in best(read('yolo-test.csv'),'class')]
    pages = [('Webcam',live),('ONNX theo ảnh',images),('YOLO theo hộp',boxes)]
    title = 'Kết quả tốt nhất theo F1 • Windows'
    notes = ['Chọn một hàng nguyên vẹn có F1 cao nhất trong từng nhóm. Đây là kết quả chọn lọc sau thử nghiệm.',
             'Webcam có hướng dẫn trên một người. Tính theo lượt hợp lệ, nhận cảnh báo đến 0,6 giây sau hiệu lệnh.',
             'Nhắm mắt chỉ xét phiên 2. Quay qua lại chọn trong 3 phiên trực tiếp. Loại phép phát lại.',
             'Ngáp và quay qua lại tách theo hành vi. Mỗi phép thử có một nửa số lượt đối chứng.',
             'ONNX chấm sự hiện diện trong 1.952 ảnh test. YOLO chấm theo hộp trên cùng tập test.',
             'Mỗi dòng có thể khác cấu hình. Dòng all lấy từ một lần đo chung, không lấy trung bình các dòng tốt nhất.',
             'Kết quả thuộc nhiều phiên bản Windows. Chưa đo trên Android hoặc xác nhận trên tập độc lập mới.']
    md=['# '+title,'',*notes,'']
    with xlsxwriter.Workbook(str(DIST/'KetQuaTotNhat.xlsx')) as book:
        head=book.add_format({'bold':True,'bg_color':'#263871','font_color':'white'})
        pct=book.add_format({'num_format':'0.00%'})
        for name,items in pages:
            ws=book.add_worksheet(name)
            ws.freeze_panes(1,1)
            cols=list(items[0])
            ws.write_row(0,0,cols,head)
            md+=['## '+name,'','| '+' | '.join(cols)+' |','|'+'---|'*len(cols)]
            for i,row in enumerate(items,1):
                line=[]
                for j,(k,v) in enumerate(row.items()):
                    is_rate=isinstance(v,float) and k!='Ngưỡng'
                    ws.write(i,j,v,pct if is_rate else None)
                    line.append(f'{v:.2%}'.replace('.',',') if is_rate else str(v))
                md.append('| '+' | '.join(line)+' |')
            ws.autofit()
            md.append('')
        ws=book.add_worksheet('Phạm vi')
        ws.set_column(0,0,135)
        ws.write(0,0,title,head)
        ws.write_column(1,0,notes)
    (ROOT/'docs/best-results.md').write_text('\n'.join(md),encoding='utf8')


if __name__=='__main__':
    export()
