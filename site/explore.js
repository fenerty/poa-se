"use strict";
// Keep links to former homepage sections working at both the Pages root and site/explore.html.
(()=>{
 const destinations={
   dashboard:"dashboard.html", routeTitle:"library.html", forest:"study.html#forest",
   modelHead:"study.html#forest", feature:"signals.html#test", mini:"signals.html#test",
   campusTitle:"campus.html"
 };
 function follow(){
   const hash=location.hash.slice(1);
   if(Object.hasOwn(destinations,hash)){
     location.replace(new URL(destinations[hash],document.baseURI).href);
   }
 }
 addEventListener("hashchange",follow);
 follow();
})();
