import docx,sys
d=docx.Document(sys.argv[1]+'/tpl.docx')
for t in d.tables:
  for r in t.rows:
    print([ (c.width, len(c.paragraphs)) for c in r.cells], r.height, r.cells[0].text[:30].encode('utf8'))
s=d.sections[0]; print(s.page_width,s.page_height,s.top_margin,s.left_margin)
for i in (15,): pass
t=d.tables[0]; print(t.rows[5].cells[0]._tc.xml[-2500:].encode('utf8'))
