import pdfplumber

path = r'D:\work\VIVOSkinExpe\deepskin\foundation_model\Attention Is All You Need.pdf'

with pdfplumber.open(path) as pdf:
    text = ''
    for page in pdf.pages:
        t = page.extract_text()
        if t:
            text += t + '\n---PAGE---\n'
    print(f'Pages: {len(pdf.pages)}')

with open(r'D:\work\VIVOSkinExpe\deepskin\_transformer_text.txt', 'w', encoding='utf-8') as f:
    f.write(text)

print(f'Done, total chars: {len(text)}')
