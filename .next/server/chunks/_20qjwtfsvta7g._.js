(()=>{"use strict";module.exports=[4066,a=>{var b=a.i(89171),c=a.i(62294);a.s(["GET",0,async function(){try{let a=(0,c.f)(),[d]=await a`
      SELECT
        COUNT(*)::int AS total_nodes,
        COUNT(*) FILTER (WHERE is_focal_network = true)::int AS focal_nodes,
        COALESCE(ROUND(SUM(capacity_mtpa)::numeric, 2), 0)::float8 AS total_capacity_mtpa
      FROM dim_plants
    `,[e]=await a`
      SELECT
        COUNT(*)::int AS live_events,
        COALESCE(ROUND(AVG(pred_disruption_prob_72h)::numeric, 4), 0)::float8 AS avg_disruption_prob,
        COALESCE(ROUND(SUM(margin_at_risk_cr)::numeric, 3), 0)::float8 AS total_margin_at_risk_cr,
        COALESCE(ROUND(AVG(pred_fuel_penalty_kg_t)::numeric, 2), 0)::float8 AS avg_fuel_penalty_kg_t
      FROM fact_live_risk
    `,[f]=await a`
      SELECT
        COALESCE(ROUND(SUM(protected_margin_cr)::numeric, 3), 0)::float8 AS total_protected_margin_cr,
        COALESCE(ROUND(SUM(net_roi_cr)::numeric, 3), 0)::float8 AS total_net_roi_cr
      FROM fact_buffer_roi
    `,g=await a`
      SELECT
        r.id,
        r.event_ts,
        r.sim_day,
        r.uid,
        p.city,
        p.country,
        p.supply_chain_tier,
        r.src_uid,
        r.commodity,
        r.delay_days,
        r.buffer_days_remaining,
        r.pred_disruption_prob_72h,
        r.pred_fuel_penalty_kg_t,
        r.margin_at_risk_cr,
        b.net_roi_cr
      FROM fact_live_risk r
      JOIN dim_plants p ON p.uid = r.uid
      LEFT JOIN LATERAL (
        SELECT net_roi_cr
        FROM fact_buffer_roi b2
        WHERE b2.uid = r.uid AND b2.sim_day = r.sim_day
        ORDER BY b2.id DESC
        LIMIT 1
      ) b ON true
      ORDER BY r.id DESC
      LIMIT 25
    `;return b.NextResponse.json({kpis:{...d,...e,...f},recentEvents:g})}catch(c){let a=c instanceof Error?c.message:"Unknown database error";return b.NextResponse.json({error:a},{status:500})}},"dynamic",0,"force-dynamic"])},92441,a=>{var b=a.i(47909),c=a.i(74017),d=a.i(96250),e=a.i(59756),f=a.i(61916),g=a.i(74677),h=a.i(69741),i=a.i(16795),j=a.i(87718),k=a.i(95169),l=a.i(47587),m=a.i(66012),n=a.i(50304),o=a.i(70101),p=a.i(26937),q=a.i(10372),r=a.i(93695),s=a.i(9580);a.i(52474);var t=a.i(220);let u=new b.AppRouteRouteModule({definition:{kind:c.f.APP_ROUTE,page:"/api/dashboard/route",pathname:"/api/dashboard",filename:"route",bundlePath:""},distDir:".next",relativeProjectDir:"",resolvedPagePath:"[project]/app/api/dashboard/route.ts",nextConfigOutput:"",userland:()=>a.r(4066),...{}}),{workAsyncStorage:v,workUnitAsyncStorage:w,serverHooks:x}=u;a.s(["handler",0,async function(a,b,d){d.requestMeta&&(0,e.R)(a,d.requestMeta),u.isDev&&(0,e.i)(a,"devRequestTimingInternalsEnd",process.hrtime.bigint());let v="/api/dashboard/route";v=v.replace(/\/index$/,"")||"/";let{instrumentation:w}=await u.ensureInstrumentation(a,{deferSpans:!0});return u.traceRequest(a,{tracer:(0,f.v)(),spanName:`${a.method||"GET"} ${v}`,httpTarget:a.url,instrumentation:w},(w,x)=>(async function(a,b,d,v,w,x,y){let z=await u.prepare(a,b,{srcPage:v,multiZoneDraftMode:w});if(!z)return b.statusCode=400,b.end("Bad Request"),null==d.waitUntil||d.waitUntil.call(d,Promise.resolve()),null;let{buildId:A,deploymentId:B,params:C,nextConfig:D,parsedUrl:E,isDraftMode:F,prerenderManifest:G,routerServerContext:H,isOnDemandRevalidate:I,revalidateOnlyGenerated:J,resolvedPathname:K,clientReferenceManifest:L,serverActionsManifest:M,previewProps:N}=z,O=(0,h.f)(v),P=!!G.routes[K]&&(u.isDev||(0,s.f)(K,u.cacheOwner,G.routes[K])),Q=!!(G.dynamicRoutes[O]||P);if(Q&&!F){let c=G.dynamicRoutes[O];if(c&&!1===c.fallback&&!P){if(D.adapterPath)return await (async()=>((null==H?void 0:H.render404)?await H.render404(a,b,E,!1):b.end("This page could not be found"),null))();throw new r.NoFallbackError}}let R=null;!Q||u.isDev||F||(R="/index"===(R=K)?"/":R),M&&L&&(0,g.f)({page:v,clientReferenceManifest:L,serverActionsManifest:M});let S=a.method||"GET",T=(0,f.v)(),U=!!(null==H?void 0:H.isWrappedByNextServer),V=!!(0,e.w)(a,"minimalMode"),W=(0,e.w)(a,"incrementalCache")||await u.getIncrementalCache(a,D,N,G,V);null==W||W.resetRequestCache(),globalThis.__incrementalCache=W;let X={params:C,previewProps:N,renderOpts:{experimental:{authInterrupts:!!D.experimental.authInterrupts,useCacheTimeout:D.experimental.useCacheTimeout,durableUseCacheEntries:!!D.experimental.durableUseCacheEntries},cacheComponents:!!D.cacheComponents,validationLevel:D.experimental.instantInsights.validationLevel,isDraftMode:F,incrementalCache:W,hmrRefreshHash:(0,e.w)(a,"hmrRefreshHash"),cacheLifeProfiles:D.cacheLife,staticPageGenerationTimeout:D.staticPageGenerationTimeout,waitUntil:d.waitUntil,onClose:a=>{b.closed?a():b.once("close",a)},onAfterTaskError:void 0},sharedContext:{buildId:A,deploymentId:B}},Y=new i.x(a),Z=new i.e(b),$=j.k.fromNodeNextRequest(Y,(0,j.t)(b)),_=async({previousCacheEntry:c})=>{try{if(!V&&I&&J&&!c)return b.statusCode=404,b.setHeader("x-nextjs-cache","REVALIDATED"),b.end("This page could not be found"),null;let e=null===R?await u.handle($,X):await u.prerender($,X);a.fetchMetrics=X.renderOpts.fetchMetrics;let f=X.renderOpts.pendingWaitUntil;f&&d.waitUntil&&(d.waitUntil(f),f=void 0);let g=X.renderOpts.collectedTags;if(!Q)return await (0,m.f)(Y,Z,e,f),null;{let a=await e.blob(),b=(0,o.S)(e.headers);g&&(b[q.M]=g),!b["content-type"]&&a.type&&(b["content-type"]=a.type);let c=void 0!==X.renderOpts.collectedRevalidate&&!(X.renderOpts.collectedRevalidate>=q.Q)&&X.renderOpts.collectedRevalidate,d=void 0===X.renderOpts.collectedExpire||X.renderOpts.collectedExpire>=q.Q?!1!==c&&c>0?D.expireTime:void 0:X.renderOpts.collectedExpire;return{value:{kind:t.x.APP_ROUTE,status:e.status,body:Buffer.from(await a.arrayBuffer()),headers:b},cacheControl:{revalidate:c,expire:d}}}}catch(b){throw(null==c?void 0:c.isStale)&&await u.onRequestError(a,b,{routerKind:"App Router",routePath:v,routeType:"route",revalidateReason:(0,l.f)({isStaticGeneration:null!==R,isOnDemandRevalidate:I})},!1,H),b}};U||void 0===a.url||null==x||x.setAttribute("http.target",a.url),await (async e=>{try{var g,h;let e=await u.handleResponse({req:a,nextConfig:D,cacheKey:R,routeKind:c.f.APP_ROUTE,isFallback:!1,previewProps:N,prerenderManifest:G,isRoutePPREnabled:!1,isOnDemandRevalidate:I,revalidateOnlyGenerated:J,responseGenerator:_,waitUntil:d.waitUntil,isMinimalMode:V});if(null!==e&&"error"in e)throw e.error;if(!Q)return;if((null==e||null==(g=e.value)?void 0:g.kind)!==t.x.APP_ROUTE)throw Error(`Invariant: app-route received invalid cache entry ${null==e||null==(h=e.value)?void 0:h.kind}`);V||b.setHeader("x-nextjs-cache",I?"REVALIDATED":e.isMiss?"MISS":e.isStale?"STALE":"HIT"),F&&b.setHeader("Cache-Control","private, no-cache, no-store, max-age=0, must-revalidate");let f=(0,o.G)(e.value.headers);V&&Q||f.delete(q.M),!e.cacheControl||b.getHeader("Cache-Control")||f.get("Cache-Control")||f.set("Cache-Control",(0,p.f)(e.cacheControl));let i=e.value.status||200,j=(0,n.f)(i)?null:e.value.body;await (0,m.f)(Y,Z,new Response(j,{headers:f,status:i}));return}catch(c){if(c instanceof r.NoFallbackError||await u.onRequestError(a,c,{routerKind:"App Router",routePath:O,routeType:"route",revalidateReason:(0,l.f)({isStaticGeneration:null!==R,isOnDemandRevalidate:I})},!1,H),Q)throw c;if(b.headersSent){if(e){let a=c instanceof Error?c:Error("Unknown app route error");e.recordException(a),e.setStatus({code:f.J.ERROR,message:a.message}),e.setAttribute("error.type",a.name)}b.writableEnded||b.destroyed||b.end()}else await (0,m.f)(Y,Z,new Response(null,{status:500}));return}finally{(()=>{if(!e)return;let a=b.statusCode;e.setAttributes({"http.status_code":a,"next.rsc":!1}),a&&a>=500&&(e.setStatus({code:f.J.ERROR}),e.setAttribute("error.type",a.toString()));let c=T.getRootSpanAttributes();if(!c)return;if(c.get("next.span_type")!==k.q.handleRequest)return console.warn(`Unexpected root span type '${c.get("next.span_type")}'. Please report this Next.js issue https://github.com/vercel/next.js`);let d=c.get("next.route")||O,g=`${S} ${d}`;e.setAttributes({"next.route":d,"http.route":d,"next.span_name":g}),e.updateName(g),y&&y!==e&&(y.setAttribute("http.route",d),y.updateName(g))})()}})(x)})(a,b,d,v,!1,w,x))},"patchFetch",0,function(){return(0,d.f)({workAsyncStorage:v,workUnitAsyncStorage:w})},"routeModule",0,u,"serverHooks",0,x,"workAsyncStorage",0,v,"workUnitAsyncStorage",0,w])}];})()

//# sourceMappingURL=_20qjwtfsvta7g._.js.map