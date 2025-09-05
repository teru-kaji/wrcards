import re
import argparse
import csv
from pathlib import Path

ZEN2HAN = str.maketrans('０１２３４５６７８９', '0123456789')

def detect_encoding(file_path):
    for enc in ['cp932', 'shift_jis', 'utf-8']:
        try:
            with open(file_path, encoding=enc) as f:
                f.read()
            return enc
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError('encoding', b'', 0, 1, 'No suitable encoding found')

def extract_date(text):
    zen2han = str.maketrans('０１２３４５６７８９', '0123456789')
    m = re.search(r'([０-９\d]{4})年\s*([０-９\d]{1,2})月\s*([０-９\d]{1,2})日', text)
    if m:
        yyyy = m.group(1).translate(zen2han)
        mm = m.group(2).translate(zen2han).zfill(2)
        dd = m.group(3).translate(zen2han).zfill(2)
        return f"{yyyy}{mm}{dd}"
    m2 = re.search(r'(\d{6})', text)
    return m2.group(1) if m2 else "日付不明"

def normalize_track_name(raw):
    m = re.search(r'ボートレース([^\d\n]{2,})', raw)
    if m:
        name = m.group(1).replace('　', '').replace(' ', '')
        return 'ボートレース' + name
    return 'ボートレース不明'

def normalize_race_no(race_str):
    race_str = race_str.translate(ZEN2HAN)
    race_str = race_str.replace('Ｒ', 'R').replace('　', '').replace(' ', '')
    return race_str

def parse_race_blocks(track_text, encoding):
    races = []
    race_pattern = re.compile(
        r'[ 　]*([０-９0-9]{1,2})[ＲR][\s\S]*?\n-+\n([\s\S]*?)(?=\n[ 　]*[０-９0-9]{1,2}[ＲR]|\n\d{2}BEND|\Z)',
        re.DOTALL
    )
    for m in race_pattern.finditer(track_text):
        race_no = normalize_race_no(m.group(1))
        body = m.group(2)
        for line in body.split('\n'):
            if not line.strip() or not re.match(r'\d', line):
                continue
            try:
                line_bytes = line.encode(encoding)
                fields = [
                    (0, 2),    # 艇番（2バイト）
                    (2, 6),    # 登番（4バイト）
                    (6, 14),   # 選手名（8バイト=全角4文字）
                    (14, 16),  # 年齢（2バイト）
                    (16, 20),  # 支部（4バイト=全角2文字）
                    (20, 22),  # 体重（2バイト）
                    (22, 24),  # 級別(2バイト)
                    (24, 29),  # 全国勝率（5バイト）
                    (29, 35),  # 全国2率（6バイト）
                    (35, 40),  # 当地勝率（5バイト）
                    (40, 46),  # 当地2率（6バイト）
                    (46, 49),  # モーターNO（3バイト）
                    (49, 55),  # モーター2率（6バイト）
                    (55, 58),  # ボートNO（2バイト）
                    (58, 64),  # ボート2率（6バイト）
                    (64, 77),  # 今節成績（24バイト=全角12文字相当）
                    (77, None) # 早見（残り全部）
                ]
                row = []
                for start, end in fields:
                    if end is None:
                        val = line_bytes[start:].decode(encoding, errors='ignore')
                    else:
                        val = line_bytes[start:end].decode(encoding, errors='ignore')
                    val = val.replace('　', '').replace(' ', '').strip()
                    row.append(val)
                row = [race_no] + row
                races.append(row)
            except Exception as e:
                print(f"パース失敗: {line} ({e})")
    return races



def main():
    parser = argparse.ArgumentParser(description='ボートレースデータ処理プログラム')
    parser.add_argument('file_path', type=str, help='入力ファイル名')
    args = parser.parse_args()
    file_path = args.file_path
    # ...（以降は元の処理と同じ）

    if not Path(file_path).exists():
        print(f"{file_path} が存在しません")
        return

    encoding = detect_encoding(file_path)
    with open(file_path, encoding=encoding) as f:
        text = f.read()

    date = extract_date(text)
    track_pattern = re.compile(r'(\d{2})BBGN([\s\S]+?)(\d{2})BEND', re.DOTALL)
    
    # 全データを保持するリスト
    all_races = []
    
    for m in track_pattern.finditer(text):
        track_number = m.group(1)  # レース場番号（例：19）
        track_text = m.group(2)
        track_name = normalize_track_name(track_text)
        
        races = parse_race_blocks(track_text, encoding)
        
        # レース場情報を各行に追加
        for row in races:
            new_row = [track_number, track_name] + row
            all_races.append(new_row)

    # 統合CSV出力
    if all_races:
        csv_name = f"全レース場統合データ_{date}.csv"
        csv_name = re.sub(r'[\\/:*?"<>|]', '', csv_name)
        with open(csv_name, 'w', encoding='utf-8-sig', newline='') as f_csv:
            writer = csv.writer(f_csv)
            # ヘッダー行
            writer.writerow([
                'レース場番号', 'レース場名', 'レース番号','艇番','選手登番','選手名','年齢','支部','体重','級別',
                '全国勝率','全国2率','当地勝率','当地2率',
                'モーターNO','モーター2率','ボートNO','ボート2率',
                '今節成績','早見'
            ])
            for row in all_races:
                writer.writerow(row)
        print(f"{csv_name} を出力しました（総レース数：{len(all_races)}）")
    else:
        print("データが見つかりませんでした")

if __name__ == '__main__':
    main()
