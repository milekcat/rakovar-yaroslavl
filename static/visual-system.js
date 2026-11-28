(()=>{"use strict";const body=document.body;if(!body.classList.contains("rakovar-visual"))return;
const scene=document.querySelector(".site-scene"),image=scene?.querySelector("img");
if(image){image.addEventListener("error",()=>image.remove(),{once:true});if(image.complete&&!image.naturalWidth)image.remove();}
if(matchMedia("(prefers-reduced-motion: reduce)").matches||!("IntersectionObserver" in window))return;
const observer=new IntersectionObserver(entries=>{for(const e of entries){if(e.isIntersecting){observer.unobserve(e.target);e.target.classList.add("visual-enter");}}},{threshold:.12});
document.querySelectorAll("main .section-head, main .category-showcase-head, main .hero-copy, main .live-intro").forEach(el=>observer.observe(el));
})();