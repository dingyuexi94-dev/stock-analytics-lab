// Render untrusted labels through text nodes; only static chart templates contain markup.
export function el(tag,text,cls) {
  const node=document.createElement(tag);
  if (text!==undefined) node.textContent=text;
  if (cls) node.className=cls;
  return node;
}
export function control(label,name,type,value,options={}) {
  const wrapper=el("label",undefined,"field"), title=el("span",label);
  const input=el(type==="select"?"select":"input");
  input.name=name;
  if (type==="select") {
    for (const item of options.items) {
      const [key,caption]=Array.isArray(item)?item:[item,item];
      const option=el("option",caption);
      option.value=key;
      input.append(option);
    }
  } else {
    input.type=type;
    for (const [key,val] of Object.entries(options)) input.setAttribute(key,val);
    input.required=true;
  }
  input.value=value;
  wrapper.append(title,input);
  return wrapper;
}
export function button(text,value="",type="submit",cls="primary") {
  const item=el("button",text,cls);
  item.value=value; item.type=type;
  return item;
}
export function form(fields,buttons) {
  const group=el("form"), grid=el("div",undefined,"controls"), actions=el("div",undefined,"actions");
  grid.append(...fields); actions.append(...buttons);
  group.append(grid,actions);
  return group;
}
export function choose(select,items,selected) {
  select.replaceChildren(...items.map(item=>{
    const [value,label]=Array.isArray(item)?item:[item,item];
    const option=el("option",label);option.value=value;return option;
  }));
  select.value=selected;
}
export function pane(title,note) {
  const sect=el("section",undefined,"panel");
  if (title) sect.append(el("h3",title));
  if (note) sect.append(el("p",note,"muted"));
  return sect;
}
export function chartBox(title,id,note) {
  const section=pane(title,note), graph=el("div",undefined,"plot");
  graph.dataset.chart=id;
  section.append(graph);
  return {section,graph};
}
export function table(headers,rows) {
  const wrap=el("div",undefined,"table-wrap"), grid=el("table");
  const head=grid.createTHead().insertRow(), body=grid.createTBody();
  for (const caption of headers) {
    const th=el("th",caption);th.scope="col";head.append(th);
  }
  for (const row of rows) {
    const tr=body.insertRow();
    for (const item of row) tr.append(el("td",item??"—"));
  }
  wrap.append(grid);
  return wrap;
}
export function cards(items) {
  const grid=el("div",undefined,"cards");
  for (const [label,value] of items) {
    const card=el("div",undefined,"card");
    card.append(el("span",label),el("strong",value));grid.append(card);
  }
  return grid;
}
export const fields=form=>Object.fromEntries(new FormData(form));
