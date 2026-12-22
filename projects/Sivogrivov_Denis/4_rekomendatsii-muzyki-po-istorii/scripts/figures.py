from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
out=Path('artifacts')
def draw(path,boxes,arrows,sz):
    f,ax=plt.subplots(figsize=sz); ax.set(xlim=(0,12),ylim=(0,8));ax.axis('off')
    for x,y,w,h,label,color in boxes:
        rect=FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.07',fc=color,ec='#36516f',lw=1.1);ax.add_patch(rect)
        ax.text(x+w/2,y+h/2,label,ha='center',va='center',fontsize=10,color='#142d45')
    for (x1,y1),(x2,y2),label,lo,style in arrows:
        ax.add_patch(FancyArrowPatch((x1,y1),(x2,y2),arrowstyle='-|>',mutation_scale=12,color='#36516f',lw=1.25,linestyle=style))
        if label: ax.text(*lo,label,fontsize=8,ha='center',va='center',bbox=dict(facecolor='white',edgecolor='none',pad=1.3))
    f.savefig(out/path,dpi=180,bbox_inches='tight',pad_inches=.15);plt.close(f)

draw('architecture.png',[
 (4.5,6.65,3,1,'Слушатель / аналитик\nБраузер, Swagger','#e3edf8'),
 (4.5,4.95,3,1,'Gateway\nFastAPI / HTTP','#daebff'),
 (.35,3.05,3,1,'Kafka\nmusic.listens.v1','#fff0d6'),
 (.35,1.10,3,1,'Feature service\nConsumer + repository','#daebff'),
 (4.5,1.36,3,1,'PostgreSQL\nсобытия и признаки','#e5f1e4'),
 (8.65,3.05,3,1,'Recommender service\nALS / REST','#daebff'),
 (8.65,5,3,1,'Redis\nкэш 300 с','#e5f1e4'),
 (8.65,.15,3,1,'Kafka\nmusic.features.v1','#fff0d6'),
 (.35,.12,3,.58,'music.dlq.v1','#ffe4e4')],
 [((6,6.65),(6,5.95),'HTTP',(6.55,6.28),'-'),
  ((4.5,5.35),(1.85,4.05),'publish',(3,4.83),'--'),
  ((1.85,3.05),(1.85,2.1),'consume',(2.4,2.58),'--'),
  ((3.35,1.65),(4.5,1.78),'SQL',(3.95,2.01),'-'),
  ((7.5,5.3),(8.65,3.75),'HTTP',(8.2,4.72),'-'),
  ((10.15,4.05),(10.15,5),'кэш',(10.75,4.53),'-'),
  ((6,4.95),(6,2.36),'SQL',(6.47,3.62),'-'),
  ((8.65,3.3),(7.5,2.36),'снимок',(8.1,2.78),'-'),
  ((3.35,1.18),(8.65,.67),'publish',(6.2,1.15),'--'),
  ((10.15,1.15),(10.15,3.05),'consume',(10.75,2.07),'--'),
  ((1.85,1.1),(1.85,.70),'ошибка',(2.65,.87),'--')],(10,6))
draw('patterns.png',[
 (.45,6.2,4,1.1,'StrategyFactory\ncreate(name, backend)','#e3edf8'),
 (7.5,6.2,4,1.1,'Recommender\nrecommend(user_id, k, algorithm)','#e3edf8'),
 (.45,3.6,4,1.1,'PopularityStrategy\nfit(), scores()','#e2f1e5'),
 (7.5,3.6,4,1.1,'ALSStrategy\nfit(), scores()','#e2f1e5'),
 (.45,.9,4,1.1,'FeatureHandler\n__call__(payload)','#e3edf8'),
 (7.5,.9,4,1.1,'Repository\nrecord(), snapshot()','#e2f1e5')],
 [((4.45,6.75),(7.5,6.75),'создаёт стратегию',(6,7.05),'-'),
 ((2.45,6.2),(2.45,4.7),'создаёт',(3,5.45),'-'),
 ((4.45,6.35),(7.5,4.7),'создаёт',(6,5.6),'-'),
 ((9.5,6.2),(9.5,4.7),'вызывает',(10.1,5.45),'-'),
 ((4.45,1.45),(7.5,1.45),'сохраняет',(6,1.77),'-')],(9,4.8))
m=json.loads((out/'evaluation.json').read_text())
navy, teal, amber = '#214677', '#008379', '#bd5d19'
fig, axes = plt.subplots(1,2,figsize=(10,3.3))
for j, label in enumerate(['Потери на обучении', 'Recall@10 на валидации']):
    ax = axes[j]
    series = [r[j] for r in m['diagnostic']]
    ax.plot(range(1,25), series, color=navy, marker='.', label='λ = 0,3')
    if j:
        curve = m['curves']['3.0']
        ax.plot(range(1,len(curve)+1), [r['recall'] for r in curve], color=teal, marker='o',label='λ = 3')
        ax.scatter(4,curve[3]['recall'],color=amber,s=55,zorder=4)
        ax.legend(loc='lower right',frameon=False)
    ax.set(title=label,xlabel='Итерация',xticks=[1,4,8,12,16,20,24])
    ax.grid(alpha=.2)
fig.tight_layout()
fig.savefig(out/'training_curve.png',dpi=180)
plt.close(fig)
fig,ax=plt.subplots(figsize=(9,3.1))
for i,(key,name,col) in enumerate([('popularity','Популярность','#8898af'),('original','Исходная ALS',navy),('als','Настроенная ALS',teal),('genre','По жанру',amber)]):
    vals=[r['metrics'][key]['recall_at_10']*100 for r in m['holdout']]
    ax.barh(i,sum(vals)/len(vals),color=col,height=.5)
    ax.scatter(vals,[i]*len(vals),facecolor='white',edgecolor=col,s=27,zorder=4)
    ax.text(64,i,f'{sum(vals)/len(vals):.2f} %',va='center',color=col,weight='bold')
ax.set(yticks=range(4),yticklabels=['Популярность','Исходная ALS','Настроенная ALS','По жанру'],xlabel='Recall@10, %',xlim=(0,74))
ax.grid(axis='x',alpha=.15)
fig.tight_layout()
fig.savefig(out/'metrics.png',dpi=180)
