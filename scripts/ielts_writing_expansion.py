"""Original practice material. All numerical datasets are fictional, not official papers."""
from pathlib import Path
from html import escape

# Stable ID, variant, type, title, Task 1, figure data / letter points, Task 2.
FORMS = [
(100003,'academic','line_graph','Library visits', 'The line graph shows annual visits to three libraries in a fictional town between 2019 and 2023.', {'labels':['2019','2020','2021','2022','2023'],'series':{'Central':[60,42,48,66,80],'Riverside':[25,20,28,38,45],'Hilltop':[42,35,32,30,28]},'unit':'Visits (thousands)','max':100}, 'Some people believe public libraries should focus on lending physical books, while others think digital services should be their main priority. Discuss both views and give your opinion.'),
(100004,'academic','bar_chart','Commuting choices','The bar chart compares the percentage of employees using four modes of transport in two fictional towns.', {'labels':['Car','Bus','Bicycle','Walking'],'series':{'Northbridge':[48,30,12,10],'Westford':[30,24,26,20]},'unit':'Employees (%)','max':60}, 'Many employers are encouraging staff to travel to work by bicycle. What are the advantages and disadvantages of this approach?'),
(100005,'academic','pie_chart','Household energy','The pie charts show how energy was used in a fictional household in 2010 and 2025.', {'labels':['Heating','Hot water','Lighting','Appliances'],'series':{'2010':[50,25,10,15],'2025':[35,20,8,37]},'unit':'Share of energy use (%)'}, 'Some people think governments should set strict energy-efficiency standards for homes. To what extent do you agree or disagree?'),
(100006,'academic','table','Community courses','The table compares enrolment and completion in four adult education courses at a fictional learning centre in 2025.', {'headers':['Course','Enrolled','Completed','Average age'],'rows':[['Cooking',120,96,35],['Computing',180,153,42],['Photography',90,63,29],['Gardening',75,60,51]]}, 'More adults are returning to education after years of employment. Why is this happening, and what can institutions do to support them?'),
(100007,'academic','map','Riverside park','The maps show the layout of a fictional riverside park in 2000 and after redevelopment in 2025.', {'kind':'park'}, 'In many cities, public green spaces are being replaced by housing. Is this a positive or negative development?'),
(100008,'academic','mixed_chart','Sports centre usage','The chart and table show annual visits and average visit duration at a fictional sports centre.', {'labels':['2021','2022','2023','2024'],'series':{'Visits':[40,55,63,72]},'unit':'Visits (thousands)','max':80,'headers':['Year','Average duration (minutes)'],'rows':[['2021',55],['2022',60],['2023',65],['2024',70]]}, 'Some argue that schools should spend more time on physical education even if this reduces time for other subjects. To what extent do you agree or disagree?'),
(100009,'general-training','formal_letter','Delayed delivery','You ordered a desk from a furniture company. It has not arrived, although the promised delivery date has passed. Write a letter to the customer service manager.', ['Give details of the order and the agreed delivery date.','Explain how the delay has affected you.','Say what action you would like the company to take.'], 'Online shopping has changed the way people buy everyday goods. Do the advantages of this change outweigh the disadvantages?'),
(100010,'general-training','semi_formal_letter','Neighbourhood garden','A neighbour has invited you to help organise a community garden, but you cannot attend the first planning meeting. Write a letter to your neighbour.', ['Thank your neighbour and explain why you cannot attend.','Describe how you could contribute to the garden.','Suggest a way to discuss the plans later.'], 'Many people no longer know their neighbours well. What are the reasons for this, and how could stronger neighbourhood relationships be encouraged?'),
]
COLORS=['#2455a4','#ad5720','#197658','#7951a8']
ASSET_DIR=Path(__file__).resolve().parents[1]/'web_portal/assets/ielts-writing'

def svg(title, body, height=420):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 700 {height}" role="img" aria-label="{escape(title,quote=True)}"><rect width="700" height="{height}" fill="white"/><g font-family="Arial,sans-serif" fill="#172338" font-size="15">{body}</g></svg>\n'

def txt(x,y,t,extra=''):
    return f'<text x="{x}" y="{y}" {extra}>{escape(str(t))}</text>'

def chart(title,d,kind):
    if kind=='map':
        body=txt(350,30,title,'text-anchor="middle" font-size="20" font-weight="bold"')
        for i,year in enumerate(['2000','2025']):
            x=25+i*350
            body+=txt(x+150,62,year,'text-anchor="middle" font-weight="bold"')
            body+=f'<g transform="translate({x} 80)"><rect width="300" height="260" fill="#e4f1dc" stroke="#64748b"/><rect width="300" height="38" fill="#a8d7ed"/>'
            body+=txt(150,24,'River','text-anchor="middle"')
            body+='<path d="M150 260 V50" stroke="#b39b73" stroke-width="15" fill="none"/>'
            body+=txt(150,280,'Entrance','text-anchor="middle"')+txt(280,58,'N ↑','text-anchor="end"')
            if i==0:
                boxes=[(18,65,112,85,'Grass field','#b7d6a8'),(175,65,105,85,'Woodland','#9fc69e'),(18,168,112,68,'Car park','#d5d5d5'),(175,168,105,68,'Pond','#a8d7ed')]
            else:
                boxes=[(18,65,112,85,'Playground','#f3d6a5'),(175,65,105,85,'Woodland','#9fc69e'),(18,168,112,68,'Café','#e8c0a0'),(175,168,105,68,'Pond','#a8d7ed')]
            for bx,by,w,h,label,color in boxes:
                body+=f'<rect x="{bx}" y="{by}" width="{w}" height="{h}" rx="5" fill="{color}" stroke="#81918b"/>'+txt(bx+w/2,by+h/2+5,label,'text-anchor="middle" font-size="13"')
            if i: body+='<path d="M0 155 H300" stroke="#b39b73" stroke-width="8" stroke-dasharray="7 3"/>'
            body+='</g>'
        return svg(title,body,390)
    if kind=='pie_chart':
        import math
        body=txt(350,30,title,'text-anchor="middle" font-size="20" font-weight="bold"')
        for j,(year,values) in enumerate(d['series'].items()):
            assert sum(values)==100
            cx=180+340*j; cy=190; r=108; a=-math.pi/2
            body+=txt(cx,65,year,'text-anchor="middle" font-weight="bold"')
            for i,v in enumerate(values):
                b=a+2*math.pi*v/100; x1=cx+r*math.cos(a); y1=cy+r*math.sin(a); x2=cx+r*math.cos(b); y2=cy+r*math.sin(b)
                body+=f'<path d="M{cx} {cy} L{x1:.2f} {y1:.2f} A{r} {r} 0 {int(v>50)} 1 {x2:.2f} {y2:.2f} Z" fill="{COLORS[i]}" stroke="white"/>'
                m=(a+b)/2; body+=txt(round(cx+70*math.cos(m)),round(cy+70*math.sin(m))+5,f'{v}%','fill="white" text-anchor="middle" font-weight="bold"'); a=b
        for i,label in enumerate(d['labels']):
            x=45+(i%2)*330;y=335+(i//2)*30;body+=f'<rect x="{x}" y="{y-12}" width="15" height="15" fill="{COLORS[i]}"/>'+txt(x+22,y,label)
        return svg(title,body,390)
    body=txt(350,28,title,'text-anchor="middle" font-size="20" font-weight="bold"')
    if kind=='table': return svg(title,body+table(d,65),260)
    labels=d['labels']; series=d['series']; maximum=d['max']; x0=72;y0=285;w=590;h=205
    body+=txt(x0,55,d['unit'],'font-size="14"')
    for i in range(6):
        v=maximum*i/5;y=y0-h*i/5
        body+=f'<path d="M{x0} {y} H{x0+w}" stroke="#d7dfe7"/>'+txt(x0-10,y+5,f'{v:g}','text-anchor="end"')
    body+=f'<path d="M{x0} 80 V{y0} H{x0+w}" stroke="#34435b" fill="none"/>'
    for i,label in enumerate(labels): body+=txt(x0+w*(i+.5)/len(labels),y0+25,label,'text-anchor="middle" font-size="14"')
    for j,(label,values) in enumerate(series.items()):
        c=COLORS[j]; assert len(values)==len(labels) and max(values)<=maximum
        pts=[(x0+w*(i+.5)/len(labels),y0-h*v/maximum) for i,v in enumerate(values)]
        if kind=='line_graph':
            body+=f'<polyline points="'+ ' '.join(f'{x:.1f},{y:.1f}' for x,y in pts)+f'" fill="none" stroke="{c}" stroke-width="3"/>'
            for x,y in pts: body+=f'<circle cx="{x}" cy="{y}" r="4" fill="{c}"/>'
        else:
            bw=min(42,w/len(labels)/(len(series)+1))
            for x,y in pts: body+=f'<rect x="{x+(j-(len(series)-1)/2)*bw-bw/2}" y="{y}" width="{bw-3}" height="{y0-y}" fill="{c}"/>'
        x=80+j*190;body+=f'<rect x="{x}" y="326" width="15" height="15" fill="{c}"/>'+txt(x+23,339,label)
    if kind=='mixed_chart': return svg(title,body+table(d,375),580)
    return svg(title,body,365)

def table(d,y):
    n=len(d['headers']);w=640/n; body=''
    for i,row in enumerate([d['headers']]+d['rows']):
        for j,v in enumerate(row):
            x=30+j*w; yy=y+i*35
            body+=f'<rect x="{x}" y="{yy}" width="{w}" height="35" fill="{"#e9eff8" if not i else "white"}" stroke="#a9b8ca"/>'+txt(x+w/2,yy+22,v,'text-anchor="middle" font-size="13"'+(' font-weight="bold"' if not i else ''))
    return body

def build_forms():
    for eid,variant,kind,title,prompt,data,essay in FORMS:
        label='Academic' if variant=='academic' else 'General Training'
        first=dict(question=prompt, task_type=kind)
        if variant=='academic':
            first['question']+=' Summarise the information by selecting and reporting the main features, and make comparisons where relevant.'
            filename=f'{eid}-{kind}.svg'; first.update(figure_url='/assets/ielts-writing/'+filename,figure_alt=title+' — '+kind.replace('_',' '),visual_data=data)
        else: first.update(bullets=data)
        yield eid,label,variant,first,essay

def write_assets():
    ASSET_DIR.mkdir(parents=True,exist_ok=True)
    for eid,variant,kind,title,prompt,data,essay in FORMS:
        if variant=='academic':
            target=ASSET_DIR/f'{eid}-{kind}.svg'; content=chart(title,data,kind)
            if target.exists() and target.read_text(encoding='utf8')!=content: raise ValueError(f'Asset conflict: {target}')
            if not target.exists(): target.write_text(content,encoding='utf8')

if __name__=='__main__': write_assets()
