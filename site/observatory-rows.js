"use strict";
(()=>{
 const data=window.POA_OBSERVATORY;
 if(!data)return;
 const unpack=(kind,fields)=>{
  if(fields===null)return null;
  const keys=data.columns[kind];
  if(!Array.isArray(fields)||fields.length!==keys.length)throw Error("Unexpected Medicare fields");
  return Object.fromEntries(keys.map((key,i)=>[key,fields[i]]));
 };
 data.rows=data.records.map(fields=>{
  const row=unpack("row",fields);
  row.early=unpack("filing",row.early);
  row.latest=unpack("filing",row.latest);
  row.identity=unpack("identity",row.identity);
  return row;
 });
 delete data.records;
})();
