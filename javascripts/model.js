// Dimensions follow tutorial/make_demo_data.py. Source identity survives every split.
const sum = v => v.reduce((a,b)=>a+b,0);
const dot = (a,b) => sum(a.map((x,i)=>x*b[i]));
function compute(data,params) {
  const {L,Y,e,K}=data;
  const demand=Y.map(row=>row.map((v,j)=>v*params[j]/100));
  const induced=L.map(row=>data.regions.map((_,j)=>dot(row,demand.map(r=>r[j]))));
  const x=induced.map(sum);
  const intensity=e.map((v,i)=>v*params[3+i%2]/100);
  const C=induced.map((r,i)=>r.map(v=>v*intensity[i]));
  const D=C.map(sum);
  const [s,a,b]=params.slice(5,8).map(v=>v/100);
  // Transmission at each non-outlet node. Tributary split a goes to T2, b to O1.
  const P=[[],[]];
  for(let i=0;i<6;i++){
    const t1=i<3?s:0;
    const t2=(i===3||i===4?s:0)+t1*s*a;
    P[0].push(t1*s*(1-a)+t2*s*b);
    P[1].push((i===5?s:0)+t2*s*(1-b));
  }
  const t1=sum(D.slice(0,3))*s, t2=(D[3]+D[4]+a*t1)*s;
  const loss=(sum(D)+t1+t2)*(1-s);
  const load=d=>P.map(row=>dot(row,d));
  const M=load(D);
  const response=m=>K[0].map((v,j)=>(v*m[0]+K[1][j]*m[1])/(1+.2*sum(m)));
  const R=response(M);
  function attribute(byDemand){
    const groups=data.regions.map((_,g)=>{
      const d=D.map((v,i)=>byDemand?C[i][g]:(Math.floor(i/2)===g?v:0));
      const m=load(d);
      const without=response(load(D.map((v,i)=>Math.max(0,v-d[i]))));
      const delta=R.map((v,j)=>v-without[j]);
      return {m,delta,net:sum(delta),positive:sum(delta.map(v=>Math.max(0,v)))};
    });
    return {groups,residual:sum(R)-sum(groups.map(g=>g.net))};
  }
  return {x,C,D,P,M,R,t1,t2,loss,production:attribute(false),consumption:attribute(true)};
}
const defaults=[100,100,100,100,100,90,60,50];