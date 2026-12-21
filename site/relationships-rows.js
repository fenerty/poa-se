"use strict";
(()=>{
 const data=window.POA_RELATIONSHIPS;
 if(!data)return;
 function unpack(type,values){
  if(values===null)return null;
  const keys=data.columns[type];
  if(!Array.isArray(values)||values.length!==keys.length)throw Error("Changed "+type+" schema");
  return Object.fromEntries(keys.map((key,i)=>[key,values[i]]));
 }
 data.providers=data.records.map(record=>{
  const p=unpack("provider",record);
  p.periods=p.periods.map(values=>{
   const period=unpack("period",values);
   period.summary=unpack("location",period.summary);
   return period;
  });
  for(const key of ["qies","directory"])p[key]=unpack("location",p[key]);
  p.enrollment=unpack("enrollment",p.enrollment);
  for(const [key,type] of Object.entries({links:"link",systems:"system",tax:"tax",events:"event"})){
   p[key]=p[key].map(values=>unpack(type,values));
  }
  return p;
 });
 delete data.records;
})();
