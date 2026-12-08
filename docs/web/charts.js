const palette=["#147A94","#A16C27","#526AB0","#41826B","#8D628A","#334D65","#A4564C"];
export const percent=x=>x==null||!Number.isFinite(x)?"—":(100*x).toFixed(2)+"%";
export const decimal=(x,digits=3)=>x==null||!Number.isFinite(x)?"—":x.toLocaleString("en-US",{minimumFractionDigits:digits,maximumFractionDigits:digits});
const htmlText=value=>String(value).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");

export function plot(container,traces,options={},example=false) {
  if (!globalThis.Plotly) {
    container.textContent="Plotly could not load. Check that the vendored script is being served.";
    return;
  }
  const axes={automargin:true,gridcolor:"#e2ebf0",zerolinecolor:"#cddce5"};
  const layout={
    colorway:palette, font:{family:"system-ui, sans-serif",size:11,color:"#13283e"},
    paper_bgcolor:"#fff",plot_bgcolor:"#fff",height:options.height||320,margin:{l:48,r:19,b:57,t:example?67:45,...options.margin},
    legend:{orientation:"h",x:0,y:1.035,xanchor:"left",yanchor:"bottom",font:{size:10},title:{text:""},...options.legend},
    xaxis:{...axes,...options.xaxis},yaxis:{...axes,...options.yaxis},
    hovermode:"closest",hoverlabel:{bgcolor:"#f5f9fa",font:{color:"#13283e"},align:"left"},
    barmode:options.barmode,
    annotations:example?[{xref:"paper",yref:"paper",x:1,y:1,xanchor:"right",yanchor:"bottom",yshift:29,
      text:"Illustrative Example",showarrow:false,bgcolor:"#fff4dc",bordercolor:"#d4ac70",
      borderpad:3,font:{size:10,color:"#694821"}}]:[],
  };
  return Plotly.react(container,traces,layout,{responsive:true,displaylogo:false,scrollZoom:false,
    modeBarButtonsToRemove:["lasso2d","select2d","autoScale2d"]});
}

export function lines(container,dates,series,ylabel,pct=false,example=false) {
  return plot(container,series.map(([name,y])=>({type:"scatter",mode:"lines",x:dates,y,name,
    hovertemplate:"%{x}<br>"+htmlText(name)+": %{y:"+(pct?".2%":".4f")+"}<extra></extra>",line:{width:2}})),
    {xaxis:{type:"date"},yaxis:{title:{text:ylabel},tickformat:pct?".1%":undefined}},example);
}
export function heatmap(container,z,x,y,label,example=false,options={}) {
  return plot(container,[{type:"heatmap",z,x,y,colorbar:{title:{text:label}},colorscale:[[0,"#193a60"],[.5,"#ddeaf0"],[1,"#bf8a42"]],
    hovertemplate:"%{y} / %{x}<br>"+htmlText(label)+": %{z:.4f}<extra></extra>",...options}],
    {xaxis:{type:"category"},yaxis:{type:"category",autorange:"reversed"}},example);
}
export function cloud(container,result,assets,example) {
  const make=(points,name,mode,option)=>({
    type:"scatter",mode,name,x:points.map(x=>x.vol),y:points.map(x=>x.annualMean),
    customdata:points.map(point=>[decimal(point.sharpe),assets.map((asset,i)=>htmlText(asset)+": "+percent(point.w[i])).join("<br>")]),
    hovertemplate:"<b>%{fullData.name}</b><br>Annualized arithmetic mean: %{y:.2%}<br>Annualized volatility: %{x:.2%}<br>Sharpe: %{customdata[0]}<br><br><b>Asset weights</b><br>%{customdata[1]}<extra></extra>",
    ...option,
  });
  const traces=[make(result.cloud,"Feasible allocations","markers",{marker:{size:6,color:"#459caf",opacity:.5}}),
    make(result.frontier,"Solved efficient frontier","lines+markers",{line:{color:"#a16c27",width:3},marker:{size:4}})];
  result.cases.forEach((item,i)=>traces.push(make([item],item.method,"markers",{marker:{size:10,color:palette[i%palette.length],symbol:"diamond"}})));
  return plot(container,traces,{height:480,margin:{t:example?91:69},xaxis:{title:{text:"Annualized volatility"},tickformat:".1%"},
    yaxis:{title:{text:"Annualized arithmetic mean"},tickformat:".1%"}},example);
}
export function weights(container,assets,cases,example) {
  const bottom=76+22*Math.ceil(assets.length/2);
  return plot(container,assets.map((name,i)=>({type:"bar",name,orientation:"h",x:cases.map(item=>item.w[i]),
    y:cases.map(item=>item.method),hovertemplate:"%{y}<br>%{fullData.name}: %{x:.2%}<extra></extra>"})),
    {height:296+bottom,margin:{l:116,b:bottom},barmode:"stack",
      legend:{y:-.31,yanchor:"top",entrywidth:.48,entrywidthmode:"fraction",traceorder:"normal"},
      xaxis:{title:{text:"Asset weight"},tickformat:".0%",range:[0,1.02],dtick:.25},yaxis:{autorange:"reversed"}},example);
}
