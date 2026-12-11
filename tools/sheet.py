import pymupdf,sys
from pymupdf import Pixmap
s=sys.argv[1]; name=sys.argv[2]; cols=int(sys.argv[3]); dpi=int(sys.argv[4])
src=pymupdf.open(f'{s}/{name}.pdf'); out=pymupdf.open()
w=max(p.rect.width for p in src);h=max(p.rect.height for p in src); n=len(src); rows=-(-n//cols)
pg=out.new_page(width=w*cols,height=h*rows)
for i,p in enumerate(src): pg.show_pdf_page(pymupdf.Rect(w*(i%cols),h*(i//cols),w*(i%cols)+p.rect.width,h*(i//cols)+p.rect.height),src,i)
pg.get_pixmap(dpi=dpi).save(f'{s}/{name}_sheet.png'); print(n,w,h)
