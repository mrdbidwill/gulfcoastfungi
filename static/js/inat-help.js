// iNaturalist Help page: the search-address builder and the field-list filter (pages/templates/pages/inat_help.html).
(function(){
 var $=function(i){return document.getElementById(i)};
 $("bld").addEventListener("submit",function(e){e.preventDefault()});
 var ids=["b_user","b_taxon","b_fungi","b_place","b_pnum","b_d1","b_d2","b_month","b_field","b_fval","b_q","b_on","b_qg"];
 function enc(s){return encodeURIComponent(s).replace(/%2C/g,",")}
 function build(){
  var p=[], w=[], v=function(i){return $(i).value.trim()};
  var us=v("b_user").replace(/@/g,"").replace(/\s*,\s*/g,",").replace(/^,+|,+$/g,"");
  if(us) p.push("user_id="+enc(us));
  if(v("b_taxon")) p.push("taxon_name="+enc(v("b_taxon")));
  else if($("b_fungi").checked) p.push("taxon_id=47170");
  var pl=$("b_place").value; $("b_pnum_w").hidden=(pl!=="other");
  if(pl==="other"){ if(/^\d+$/.test(v("b_pnum"))) p.push("place_id="+v("b_pnum")); else w.push("Enter a place number (digits only), or choose a place."); }
  else p.push("place_id="+pl);
  if(v("b_d1")) p.push("d1="+v("b_d1"));
  if(v("b_d2")) p.push("d2="+v("b_d2"));
  if(v("b_d1")&&v("b_d2")&&v("b_d1")>v("b_d2")) w.push("The 'from' date is after the 'to' date.");
  var m=v("b_month").replace(/\s+/g,"");
  if(m){ var ms=m.split(","), ok=ms.every(function(x){return /^\d{1,2}$/.test(x)&&+x>=1&&+x<=12});
   if(ok) p.push("month="+ms.map(Number).join(",")); else w.push("Months must be numbers 1 to 12 separated by commas, e.g. 6,7,8."); }
  if(v("b_field")) p.push("field:"+encodeURIComponent(v("b_field")).replace(/%28/g,"(").replace(/%29/g,")")+(v("b_fval")?"="+enc(v("b_fval")):""));
  else if(v("b_fval")) w.push("A field value needs a field name.");
  if(v("b_q")){ p.push("q="+enc(v("b_q"))); if(v("b_on")) p.push("search_on="+v("b_on")); }
  var qg=v("b_qg"); if(qg==="any") p.push("quality_grade=any&verifiable=any"); else if(qg==="casual") p.push("quality_grade=casual&verifiable=any"); else if(qg) p.push("quality_grade="+qg);
  var u="https://www.inaturalist.org/observations?"+p.join("&");
  $("b_url").textContent=u; $("b_go").href=u; $("b_msg").textContent="";
  $("b_warn").hidden=!w.length; $("b_warn").textContent=w.join(" ");
 }
 ids.forEach(function(i){ $(i).addEventListener("input",build); $(i).addEventListener("change",build); });
 $("b_copy").addEventListener("click",function(){
  var u=$("b_url").textContent;
  if(navigator.clipboard) navigator.clipboard.writeText(u).then(function(){$("b_msg").textContent="Copied."},function(){$("b_msg").textContent="Select the address and copy it."});
  else $("b_msg").textContent="Select the address and copy it.";
 });
 build();
 // Values the browser restored after Back, in the folded "More options": show them.
 if(["b_month","b_field","b_fval","b_q","b_on","b_qg"].some(function(i){return $(i).value})) document.querySelector("details.more").open=true;
 var rows=[].slice.call(document.querySelectorAll("#f_t tr[data-s]"));
 function filt(){
  var q=$("f_q").value.trim().toLowerCase(), k=0;
  rows.forEach(function(r){ var on=!q||r.getAttribute("data-s").indexOf(q)>=0; r.hidden=!on; if(on)k++; });
  if(q) $("f_d").open=true;
  $("f_n").textContent=q?(k+" of "+rows.length+" fields match."):"";
 }
 $("f_q").addEventListener("input",filt); filt();
})();
