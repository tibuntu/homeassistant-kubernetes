var e=globalThis,t=e.ShadowRoot&&(e.ShadyCSS===void 0||e.ShadyCSS.nativeShadow)&&`adoptedStyleSheets`in Document.prototype&&`replace`in CSSStyleSheet.prototype,n=Symbol(),r=/* @__PURE__ */ new WeakMap,i=class{constructor(e,t,r){if(this._$cssResult$=!0,r!==n)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=e,this.t=t}get styleSheet(){let e=this.o,n=this.t;if(t&&e===void 0){let t=n!==void 0&&n.length===1;t&&(e=r.get(n)),e===void 0&&((this.o=e=new CSSStyleSheet).replaceSync(this.cssText),t&&r.set(n,e))}return e}toString(){return this.cssText}},a=e=>new i(typeof e==`string`?e:e+``,void 0,n),o=(e,...t)=>new i(e.length===1?e[0]:t.reduce((t,n,r)=>t+(e=>{if(!0===e._$cssResult$)return e.cssText;if(typeof e==`number`)return e;throw Error(`Value passed to 'css' function must be a 'css' function result: `+e+`. Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.`)})(n)+e[r+1],e[0]),e,n),s=(n,r)=>{if(t)n.adoptedStyleSheets=r.map(e=>e instanceof CSSStyleSheet?e:e.styleSheet);else for(let t of r){let r=document.createElement(`style`),i=e.litNonce;i!==void 0&&r.setAttribute(`nonce`,i),r.textContent=t.cssText,n.appendChild(r)}},c=t?e=>e:e=>e instanceof CSSStyleSheet?(e=>{let t=``;for(let n of e.cssRules)t+=n.cssText;return a(t)})(e):e,{is:l,defineProperty:u,getOwnPropertyDescriptor:ee,getOwnPropertyNames:te,getOwnPropertySymbols:ne,getPrototypeOf:re}=Object,ie=globalThis,ae=ie.trustedTypes,oe=ae?ae.emptyScript:``,se=ie.reactiveElementPolyfillSupport,d=(e,t)=>e,ce={toAttribute(e,t){switch(t){case Boolean:e=e?oe:null;break;case Object:case Array:e=e==null?e:JSON.stringify(e)}return e},fromAttribute(e,t){let n=e;switch(t){case Boolean:n=e!==null;break;case Number:n=e===null?null:Number(e);break;case Object:case Array:try{n=JSON.parse(e)}catch{n=null}}return n}},le=(e,t)=>!l(e,t),ue={attribute:!0,type:String,converter:ce,reflect:!1,useDefault:!1,hasChanged:le};Symbol.metadata??=Symbol(`metadata`),ie.litPropertyMetadata??=/* @__PURE__ */ new WeakMap;var f=class extends HTMLElement{static addInitializer(e){this._$Ei(),(this.l??=[]).push(e)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(e,t=ue){if(t.state&&(t.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(e)&&((t=Object.create(t)).wrapped=!0),this.elementProperties.set(e,t),!t.noAccessor){let n=Symbol(),r=this.getPropertyDescriptor(e,n,t);r!==void 0&&u(this.prototype,e,r)}}static getPropertyDescriptor(e,t,n){let{get:r,set:i}=ee(this.prototype,e)??{get(){return this[t]},set(e){this[t]=e}};return{get:r,set(t){let a=r?.call(this);i?.call(this,t),this.requestUpdate(e,a,n)},configurable:!0,enumerable:!0}}static getPropertyOptions(e){return this.elementProperties.get(e)??ue}static _$Ei(){if(this.hasOwnProperty(d(`elementProperties`)))return;let e=re(this);e.finalize(),e.l!==void 0&&(this.l=[...e.l]),this.elementProperties=new Map(e.elementProperties)}static finalize(){if(this.hasOwnProperty(d(`finalized`)))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(d(`properties`))){let e=this.properties,t=[...te(e),...ne(e)];for(let n of t)this.createProperty(n,e[n])}let e=this[Symbol.metadata];if(e!==null){let t=litPropertyMetadata.get(e);if(t!==void 0)for(let[e,n]of t)this.elementProperties.set(e,n)}this._$Eh=/* @__PURE__ */ new Map;for(let[e,t]of this.elementProperties){let n=this._$Eu(e,t);n!==void 0&&this._$Eh.set(n,e)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(e){let t=[];if(Array.isArray(e)){let n=new Set(e.flat(1/0).reverse());for(let e of n)t.unshift(c(e))}else e!==void 0&&t.push(c(e));return t}static _$Eu(e,t){let n=t.attribute;return!1===n?void 0:typeof n==`string`?n:typeof e==`string`?e.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(e=>this.enableUpdating=e),this._$AL=/* @__PURE__ */ new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(e=>e(this))}addController(e){(this._$EO??=/* @__PURE__ */ new Set).add(e),this.renderRoot!==void 0&&this.isConnected&&e.hostConnected?.()}removeController(e){this._$EO?.delete(e)}_$E_(){let e=/* @__PURE__ */ new Map,t=this.constructor.elementProperties;for(let n of t.keys())this.hasOwnProperty(n)&&(e.set(n,this[n]),delete this[n]);e.size>0&&(this._$Ep=e)}createRenderRoot(){let e=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return s(e,this.constructor.elementStyles),e}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(e=>e.hostConnected?.())}enableUpdating(e){}disconnectedCallback(){this._$EO?.forEach(e=>e.hostDisconnected?.())}attributeChangedCallback(e,t,n){this._$AK(e,n)}_$ET(e,t){let n=this.constructor.elementProperties.get(e),r=this.constructor._$Eu(e,n);if(r!==void 0&&!0===n.reflect){let i=(n.converter?.toAttribute===void 0?ce:n.converter).toAttribute(t,n.type);this._$Em=e,i==null?this.removeAttribute(r):this.setAttribute(r,i),this._$Em=null}}_$AK(e,t){let n=this.constructor,r=n._$Eh.get(e);if(r!==void 0&&this._$Em!==r){let e=n.getPropertyOptions(r),i=typeof e.converter==`function`?{fromAttribute:e.converter}:e.converter?.fromAttribute===void 0?ce:e.converter;this._$Em=r;let a=i.fromAttribute(t,e.type);this[r]=a??this._$Ej?.get(r)??a,this._$Em=null}}requestUpdate(e,t,n,r=!1,i){if(e!==void 0){let a=this.constructor;if(!1===r&&(i=this[e]),n??=a.getPropertyOptions(e),!((n.hasChanged??le)(i,t)||n.useDefault&&n.reflect&&i===this._$Ej?.get(e)&&!this.hasAttribute(a._$Eu(e,n))))return;this.C(e,t,n)}!1===this.isUpdatePending&&(this._$ES=this._$EP())}C(e,t,{useDefault:n,reflect:r,wrapped:i},a){n&&!(this._$Ej??=/* @__PURE__ */ new Map).has(e)&&(this._$Ej.set(e,a??t??this[e]),!0!==i||a!==void 0)||(this._$AL.has(e)||(this.hasUpdated||n||(t=void 0),this._$AL.set(e,t)),!0===r&&this._$Em!==e&&(this._$Eq??=/* @__PURE__ */ new Set).add(e))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(e){Promise.reject(e)}let e=this.scheduleUpdate();return e!=null&&await e,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[e,t]of this._$Ep)this[e]=t;this._$Ep=void 0}let e=this.constructor.elementProperties;if(e.size>0)for(let[t,n]of e){let{wrapped:e}=n,r=this[t];!0!==e||this._$AL.has(t)||r===void 0||this.C(t,void 0,n,r)}}let e=!1,t=this._$AL;try{e=this.shouldUpdate(t),e?(this.willUpdate(t),this._$EO?.forEach(e=>e.hostUpdate?.()),this.update(t)):this._$EM()}catch(t){throw e=!1,this._$EM(),t}e&&this._$AE(t)}willUpdate(e){}_$AE(e){this._$EO?.forEach(e=>e.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(e)),this.updated(e)}_$EM(){this._$AL=/* @__PURE__ */ new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(e){return!0}update(e){this._$Eq&&=this._$Eq.forEach(e=>this._$ET(e,this[e])),this._$EM()}updated(e){}firstUpdated(e){}};f.elementStyles=[],f.shadowRootOptions={mode:`open`},f[d(`elementProperties`)]=/* @__PURE__ */ new Map,f[d(`finalized`)]=/* @__PURE__ */ new Map,se?.({ReactiveElement:f}),(ie.reactiveElementVersions??=[]).push(`2.1.2`);var de=globalThis,fe=e=>e,p=de.trustedTypes,pe=p?p.createPolicy(`lit-html`,{createHTML:e=>e}):void 0,me=`$lit$`,m=`lit$${Math.random().toFixed(9).slice(2)}$`,he=`?`+m,ge=`<${he}>`,h=document,g=()=>h.createComment(``),_=e=>e===null||typeof e!=`object`&&typeof e!=`function`,_e=Array.isArray,ve=e=>_e(e)||typeof e?.[Symbol.iterator]==`function`,ye=`[ 	
\f\r]`,v=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,be=/-->/g,xe=/>/g,y=RegExp(`>|${ye}(?:([^\\s"'>=/]+)(${ye}*=${ye}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`,`g`),Se=/'/g,Ce=/"/g,we=/^(?:script|style|textarea|title)$/i,b=(e=>(t,...n)=>({_$litType$:e,strings:t,values:n}))(1),x=Symbol.for(`lit-noChange`),S=Symbol.for(`lit-nothing`),Te=/* @__PURE__ */ new WeakMap,C=h.createTreeWalker(h,129);function Ee(e,t){if(!_e(e)||!e.hasOwnProperty(`raw`))throw Error(`invalid template strings array`);return pe===void 0?t:pe.createHTML(t)}var De=(e,t)=>{let n=e.length-1,r=[],i,a=t===2?`<svg>`:t===3?`<math>`:``,o=v;for(let t=0;t<n;t++){let n=e[t],s,c,l=-1,u=0;for(;u<n.length&&(o.lastIndex=u,c=o.exec(n),c!==null);)u=o.lastIndex,o===v?c[1]===`!--`?o=be:c[1]===void 0?c[2]===void 0?c[3]!==void 0&&(o=y):(we.test(c[2])&&(i=RegExp(`</`+c[2],`g`)),o=y):o=xe:o===y?c[0]===`>`?(o=i??v,l=-1):c[1]===void 0?l=-2:(l=o.lastIndex-c[2].length,s=c[1],o=c[3]===void 0?y:c[3]===`"`?Ce:Se):o===Ce||o===Se?o=y:o===be||o===xe?o=v:(o=y,i=void 0);let ee=o===y&&e[t+1].startsWith(`/>`)?` `:``;a+=o===v?n+ge:l>=0?(r.push(s),n.slice(0,l)+me+n.slice(l)+m+ee):n+m+(l===-2?t:ee)}return[Ee(e,a+(e[n]||`<?>`)+(t===2?`</svg>`:t===3?`</math>`:``)),r]},Oe=class e{constructor({strings:t,_$litType$:n},r){let i;this.parts=[];let a=0,o=0,s=t.length-1,c=this.parts,[l,u]=De(t,n);if(this.el=e.createElement(l,r),C.currentNode=this.el.content,n===2||n===3){let e=this.el.content.firstChild;e.replaceWith(...e.childNodes)}for(;(i=C.nextNode())!==null&&c.length<s;){if(i.nodeType===1){if(i.hasAttributes())for(let e of i.getAttributeNames())if(e.endsWith(me)){let t=u[o++],n=i.getAttribute(e).split(m),r=/([.?@])?(.*)/.exec(t);c.push({type:1,index:a,name:r[2],strings:n,ctor:r[1]===`.`?je:r[1]===`?`?Me:r[1]===`@`?Ne:T}),i.removeAttribute(e)}else e.startsWith(m)&&(c.push({type:6,index:a}),i.removeAttribute(e));if(we.test(i.tagName)){let e=i.textContent.split(m),t=e.length-1;if(t>0){i.textContent=p?p.emptyScript:``;for(let n=0;n<t;n++)i.append(e[n],g()),C.nextNode(),c.push({type:2,index:++a});i.append(e[t],g())}}}else if(i.nodeType===8){if(i.data===he)c.push({type:2,index:a});else{let e=-1;for(;(e=i.data.indexOf(m,e+1))!==-1;)c.push({type:7,index:a}),e+=m.length-1}}a++}}static createElement(e,t){let n=h.createElement(`template`);return n.innerHTML=e,n}};function w(e,t,n=e,r){if(t===x)return t;let i=r===void 0?n._$Cl:n._$Co?.[r],a=_(t)?void 0:t._$litDirective$;return i?.constructor!==a&&(i?._$AO?.(!1),a===void 0?i=void 0:(i=new a(e),i._$AT(e,n,r)),r===void 0?n._$Cl=i:(n._$Co??=[])[r]=i),i!==void 0&&(t=w(e,i._$AS(e,t.values),i,r)),t}var ke=class{constructor(e,t){this._$AV=[],this._$AN=void 0,this._$AD=e,this._$AM=t}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(e){let{el:{content:t},parts:n}=this._$AD,r=(e?.creationScope??h).importNode(t,!0);C.currentNode=r;let i=C.nextNode(),a=0,o=0,s=n[0];for(;s!==void 0;){if(a===s.index){let t;s.type===2?t=new Ae(i,i.nextSibling,this,e):s.type===1?t=new s.ctor(i,s.name,s.strings,this,e):s.type===6&&(t=new Pe(i,this,e)),this._$AV.push(t),s=n[++o]}a!==s?.index&&(i=C.nextNode(),a++)}return C.currentNode=h,r}p(e){let t=0;for(let n of this._$AV)n!==void 0&&(n.strings===void 0?n._$AI(e[t]):(n._$AI(e,n,t),t+=n.strings.length-2)),t++}},Ae=class e{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(e,t,n,r){this.type=2,this._$AH=S,this._$AN=void 0,this._$AA=e,this._$AB=t,this._$AM=n,this.options=r,this._$Cv=r?.isConnected??!0}get parentNode(){let e=this._$AA.parentNode,t=this._$AM;return t!==void 0&&e?.nodeType===11&&(e=t.parentNode),e}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(e,t=this){e=w(this,e,t),_(e)?e===S||e==null||e===``?(this._$AH!==S&&this._$AR(),this._$AH=S):e!==this._$AH&&e!==x&&this._(e):e._$litType$===void 0?e.nodeType===void 0?ve(e)?this.k(e):this._(e):this.T(e):this.$(e)}O(e){return this._$AA.parentNode.insertBefore(e,this._$AB)}T(e){this._$AH!==e&&(this._$AR(),this._$AH=this.O(e))}_(e){this._$AH!==S&&_(this._$AH)?this._$AA.nextSibling.data=e:this.T(h.createTextNode(e)),this._$AH=e}$(e){let{values:t,_$litType$:n}=e,r=typeof n==`number`?this._$AC(e):(n.el===void 0&&(n.el=Oe.createElement(Ee(n.h,n.h[0]),this.options)),n);if(this._$AH?._$AD===r)this._$AH.p(t);else{let e=new ke(r,this),n=e.u(this.options);e.p(t),this.T(n),this._$AH=e}}_$AC(e){let t=Te.get(e.strings);return t===void 0&&Te.set(e.strings,t=new Oe(e)),t}k(t){_e(this._$AH)||(this._$AH=[],this._$AR());let n=this._$AH,r,i=0;for(let a of t)i===n.length?n.push(r=new e(this.O(g()),this.O(g()),this,this.options)):r=n[i],r._$AI(a),i++;i<n.length&&(this._$AR(r&&r._$AB.nextSibling,i),n.length=i)}_$AR(e=this._$AA.nextSibling,t){for(this._$AP?.(!1,!0,t);e!==this._$AB;){let t=fe(e).nextSibling;fe(e).remove(),e=t}}setConnected(e){this._$AM===void 0&&(this._$Cv=e,this._$AP?.(e))}},T=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(e,t,n,r,i){this.type=1,this._$AH=S,this._$AN=void 0,this.element=e,this.name=t,this._$AM=r,this.options=i,n.length>2||n[0]!==``||n[1]!==``?(this._$AH=Array(n.length-1).fill(/* @__PURE__ */ new String),this.strings=n):this._$AH=S}_$AI(e,t=this,n,r){let i=this.strings,a=!1;if(i===void 0)e=w(this,e,t,0),a=!_(e)||e!==this._$AH&&e!==x,a&&(this._$AH=e);else{let r=e,o,s;for(e=i[0],o=0;o<i.length-1;o++)s=w(this,r[n+o],t,o),s===x&&(s=this._$AH[o]),a||=!_(s)||s!==this._$AH[o],s===S?e=S:e!==S&&(e+=(s??``)+i[o+1]),this._$AH[o]=s}a&&!r&&this.j(e)}j(e){e===S?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,e??``)}},je=class extends T{constructor(){super(...arguments),this.type=3}j(e){this.element[this.name]=e===S?void 0:e}},Me=class extends T{constructor(){super(...arguments),this.type=4}j(e){this.element.toggleAttribute(this.name,!!e&&e!==S)}},Ne=class extends T{constructor(e,t,n,r,i){super(e,t,n,r,i),this.type=5}_$AI(e,t=this){if((e=w(this,e,t,0)??S)===x)return;let n=this._$AH,r=e===S&&n!==S||e.capture!==n.capture||e.once!==n.once||e.passive!==n.passive,i=e!==S&&(n===S||r);r&&this.element.removeEventListener(this.name,this,n),i&&this.element.addEventListener(this.name,this,e),this._$AH=e}handleEvent(e){typeof this._$AH==`function`?this._$AH.call(this.options?.host??this.element,e):this._$AH.handleEvent(e)}},Pe=class{constructor(e,t,n){this.element=e,this.type=6,this._$AN=void 0,this._$AM=t,this.options=n}get _$AU(){return this._$AM._$AU}_$AI(e){w(this,e)}},Fe={M:me,P:m,A:he,C:1,L:De,R:ke,D:ve,V:w,I:Ae,H:T,N:Me,U:Ne,B:je,F:Pe};(0,de.litHtmlPolyfillSupport)?.(Oe,Ae),(de.litHtmlVersions??=[]).push(`3.3.3`);var Ie=(e,t,n)=>{let r=n?.renderBefore??t,i=r._$litPart$;if(i===void 0){let e=n?.renderBefore??null;r._$litPart$=i=new Ae(t.insertBefore(g(),e),e,void 0,n??{})}return i._$AI(e),i},Le=globalThis,E=class extends f{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let e=super.createRenderRoot();return this.renderOptions.renderBefore??=e.firstChild,e}update(e){let t=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(e),this._$Do=Ie(t,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return x}};E._$litElement$=!0,E.finalized=!0,Le.litElementHydrateSupport?.({LitElement:E}),(0,Le.litElementPolyfillSupport)?.({LitElement:E}),(Le.litElementVersions??=[]).push(`4.2.2`);var D=e=>(t,n)=>{n===void 0?customElements.define(e,t):n.addInitializer(()=>{customElements.define(e,t)})},Re={attribute:!0,type:String,converter:ce,reflect:!1,hasChanged:le},ze=(e=Re,t,n)=>{let{kind:r,metadata:i}=n,a=globalThis.litPropertyMetadata.get(i);if(a===void 0&&globalThis.litPropertyMetadata.set(i,a=/* @__PURE__ */ new Map),r===`setter`&&((e=Object.create(e)).wrapped=!0),a.set(n.name,e),r===`accessor`){let{name:r}=n;return{set(n){let i=t.get.call(this);t.set.call(this,n),this.requestUpdate(r,i,e,!0,n)},init(t){return t!==void 0&&this.C(r,void 0,e,t),t}}}if(r===`setter`){let{name:r}=n;return function(n){let i=this[r];t.call(this,n),this.requestUpdate(r,i,e,!0,n)}}throw Error(`Unsupported decorator location: `+r)};function O(e){return(t,n)=>typeof n==`object`?ze(e,t,n):((e,t,n)=>{let r=t.hasOwnProperty(n);return t.constructor.createProperty(n,e),r?Object.getOwnPropertyDescriptor(t,n):void 0})(e,t,n)}function k(e){return O({...e,state:!0,attribute:!1})}var Be=1e4;async function Ve(){await customElements.whenDefined(`partial-panel-resolver`);let e=document.createElement(`partial-panel-resolver`);e.hass={panels:[{url_path:`tmp`,component_name:`config`}]},e._updateRoutes(),await e.routerOptions.routes.tmp.load(),customElements.get(`ha-card`)||await customElements.whenDefined(`ha-card`)}var He=async()=>{if(!customElements.get(`ha-card`))try{await Promise.race([Ve(),new Promise((e,t)=>setTimeout(()=>t(/* @__PURE__ */ Error(`Timeout waiting for HA elements (${Be}ms)`)),Be))])}catch(e){console.warn(`[kubernetes-panel] Failed to load HA elements:`,e)}},{I:Ue}=Fe,We=e=>e.strings===void 0,Ge={ATTRIBUTE:1,CHILD:2,PROPERTY:3,BOOLEAN_ATTRIBUTE:4,EVENT:5,ELEMENT:6},Ke=e=>(...t)=>({_$litDirective$:e,values:t}),qe=class{constructor(e){}get _$AU(){return this._$AM._$AU}_$AT(e,t,n){this._$Ct=e,this._$AM=t,this._$Ci=n}_$AS(e,t){return this.update(e,t)}update(e,t){return this.render(...t)}},A=(e,t)=>{let n=e._$AN;if(n===void 0)return!1;for(let e of n)e._$AO?.(t,!1),A(e,t);return!0},j=e=>{let t,n;do{if((t=e._$AM)===void 0)break;n=t._$AN,n.delete(e),e=t}while(n?.size===0)},Je=e=>{for(let t;t=e._$AM;e=t){let n=t._$AN;if(n===void 0)t._$AN=n=/* @__PURE__ */ new Set;else if(n.has(e))break;n.add(e),Ze(t)}};function Ye(e){this._$AN===void 0?this._$AM=e:(j(this),this._$AM=e,Je(this))}function Xe(e,t=!1,n=0){let r=this._$AH,i=this._$AN;if(i!==void 0&&i.size!==0){if(t){if(Array.isArray(r))for(let e=n;e<r.length;e++)A(r[e],!1),j(r[e]);else r!=null&&(A(r,!1),j(r))}else A(this,e)}}var Ze=e=>{e.type==Ge.CHILD&&(e._$AP??=Xe,e._$AQ??=Ye)},Qe=class extends qe{constructor(){super(...arguments),this._$AN=void 0}_$AT(e,t,n){super._$AT(e,t,n),Je(this),this.isConnected=e._$AU}_$AO(e,t=!0){e!==this.isConnected&&(this.isConnected=e,e?this.reconnected?.():this.disconnected?.()),t&&(A(this,e),j(this))}setValue(e){if(We(this._$Ct))this._$Ct._$AI(e,this);else{let t=[...this._$Ct._$AH];t[this._$Ci]=e,this._$Ct._$AI(t,this,0)}}disconnected(){}reconnected(){}},$e=/* @__PURE__ */ new WeakMap,et=Ke(class extends Qe{render(e){return S}update(e,[t]){let n=t!==this.G;return n&&this.rt(void 0),(n||this.lt!==this.ct)&&(this.G=t,this.ht=e.options?.host,this.rt(this.ct=e.element)),S}rt(e){if(this.G!==void 0){if(this.isConnected||(e=void 0),typeof this.G==`function`){let t=this.ht??globalThis,n=$e.get(t);n===void 0&&(n=/* @__PURE__ */ new WeakMap,$e.set(t,n)),n.get(this.G)!==void 0&&this.G.call(this.ht,void 0),n.set(this.G,e),e!==void 0&&this.G.call(this.ht,e)}else this.G.value=e}}get lt(){return typeof this.G==`function`?$e.get(this.ht??globalThis)?.get(this.G):this.G?.value}disconnected(){this.lt===this.ct&&this.rt(void 0)}reconnected(){this.rt(this.ct)}});function M(e){return e?.user?.is_admin??!1}var tt={memory_pressure:`Memory Pressure`,disk_pressure:`Disk Pressure`,pid_pressure:`PID Pressure`,network_unavailable:`Network Unavailable`};function N(e){if(!e||e===`N/A`)return`N/A`;let t=new Date(e).getTime(),n=Math.max(0,Math.floor((Date.now()-t)/1e3));return n<60?`${n}s`:n<3600?`${Math.floor(n/60)}m`:n<86400?`${Math.floor(n/3600)}h`:`${Math.floor(n/86400)}d`}function nt(e){if(!e)return`Never`;let t=Date.now()/1e3,n=Math.max(0,Math.floor(t-e));return n<60?`${n}s ago`:n<3600?`${Math.floor(n/60)}m ago`:n<86400?`${Math.floor(n/3600)}h ago`:`${Math.floor(n/86400)}d ago`}function rt(e,t){let n=new Set(e);return n.has(t)?n.delete(t):n.add(t),n}function P(e,t){return typeof e==`object`&&e&&`message`in e&&typeof e.message==`string`&&e.message?e.message:t}function it(e){return`${Math.round(e)}m`}function at(e){return`${Math.round(e)} Mi`}function F(e){history.pushState(null,``,e),window.dispatchEvent(new CustomEvent(`location-changed`,{detail:{replace:!1}}))}var I=(e,t,n=``)=>`${e}?${n}search=${encodeURIComponent(t)}`;function L(e){return new URLSearchParams(location.search).get(e)}function R(e,t,n){return t.includes(e)?e:n}function ot(e){let t=new URLSearchParams(location.search);for(let[n,r]of Object.entries(e))r?t.set(n,r):t.delete(n);let n=t.toString();history.replaceState(history.state,``,`${location.pathname}${n?`?${n}`:``}`)}function z(e,t,n,r){var i=arguments.length,a=i<3?t:r===null?r=Object.getOwnPropertyDescriptor(t,n):r,o;if(typeof Reflect==`object`&&typeof Reflect.decorate==`function`)a=Reflect.decorate(e,t,n,r);else for(var s=e.length-1;s>=0;s--)(o=e[s])&&(a=(i<3?o(a):i>3?o(t,n,a):o(t,n))||a);return i>3&&a&&Object.defineProperty(t,n,a),a}var B=class extends E{constructor(...e){super(...e),this._data=null,this._loading=!0,this._error=null,this.pollMs=6e4,this.subscribe=!0,this.loadErrorFallback=`Failed to load data`,this.emptyMessage=`No Kubernetes clusters configured.`,this._loadingInFlight=!1,this._boundVisibilityHandler=this._handleVisibilityChange.bind(this),this._subscribeGen=0,this.prefix=``,this.tab=``,this._cluster=``,this._onLocationChange=()=>{this._inTab()&&this._readQuery()}}readQuery(){}_readQuery(){this._cluster=L(`cluster`)??``,this.readQuery()}clusterList(){return this._data?.clusters??[]}shownClusters(e){return this._cluster?e.filter(e=>e.entry_id===this._cluster):e}clusterTarget(e,t){return this.clusterList().length<2?e:`${e}${e.includes(`?`)?`&`:`?`}cluster=${encodeURIComponent(t)}`}willUpdate(e){super.willUpdate(e);let t=this.clusterList();this._cluster&&t.length&&!t.some(e=>e.entry_id===this._cluster)&&(this._cluster=``),e.has(`_cluster`)&&this._syncQuery({cluster:this._cluster})}renderClusterFilter(){let e=this.clusterList();return e.length<2?S:b`<select
      class="filter-select cluster-filter"
      aria-label="Cluster"
      .value=${this._cluster}
      @change=${e=>{this._cluster=e.target.value}}
    >
      <option value="">All clusters</option>
      ${e.map(e=>b`<option value=${e.entry_id} ?selected=${e.entry_id===this._cluster}>
            ${e.cluster_name}
          </option>`)}
    </select>`}_inTab(){return this.tab!==``&&location.pathname.replace(/\/$/,``)===`${this.prefix}/${this.tab}`}_syncQuery(e){this.isConnected&&this._inTab()&&ot(e)}connectedCallback(){super.connectedCallback(),this._readQuery(),window.addEventListener(`location-changed`,this._onLocationChange),window.addEventListener(`popstate`,this._onLocationChange),this.hasUpdated&&this._startLifecycle()}hasData(){return this._data!==null}firstUpdated(e){this._startLifecycle()}_startLifecycle(){this._loadData(),this.pollMs>0&&(this._startPolling(),document.addEventListener(`visibilitychange`,this._boundVisibilityHandler)),this.subscribe&&this._subscribeUpdates()}disconnectedCallback(){super.disconnectedCallback(),window.removeEventListener(`location-changed`,this._onLocationChange),window.removeEventListener(`popstate`,this._onLocationChange),this._subscribeGen++,this._stopPolling(),document.removeEventListener(`visibilitychange`,this._boundVisibilityHandler),this._unsubUpdates?.().catch(()=>{}),this._unsubUpdates=void 0,this._updateDebounce&&=(clearTimeout(this._updateDebounce),void 0),this._reloadTimer&&=(clearTimeout(this._reloadTimer),void 0)}_handleVisibilityChange(){document.hidden?this._stopPolling():(this._loadData(),this._startPolling())}_startPolling(){this._refreshInterval||=setInterval(()=>this._loadData(),this.pollMs)}_stopPolling(){this._refreshInterval&&=(clearInterval(this._refreshInterval),void 0)}async _subscribeUpdates(){let e=++this._subscribeGen;try{let t=await this.hass.connection.subscribeMessage(()=>this._scheduleLoad(),{type:`kubernetes/subscribe_updates`});if(!this.isConnected||e!==this._subscribeGen){t().catch(()=>{});return}this._unsubUpdates=t}catch{}}_scheduleLoad(){document.hidden||(this._updateDebounce||=setTimeout(()=>{this._updateDebounce=void 0,this._loadData()},1e3))}_scheduleReload(e){this._reloadTimer&&clearTimeout(this._reloadTimer),this._reloadTimer=setTimeout(()=>{this._reloadTimer=void 0,this._loadData()},e)}async _loadData(){if(this.isConnected&&!this._loadingInFlight){this._loadingInFlight=!0,this.hasData()||(this._loading=!0);try{await this.fetchData(),this._error=null}catch(e){this._error=P(e,this.loadErrorFallback)}finally{this._loading=!1,this._loadingInFlight=!1}}}_onOverlayKeydown(e){return t=>{t.key===`Escape`&&e!==S&&e.call(this)}}_autofocusOverlay(){return et(e=>{let t=e;t&&queueMicrotask(()=>{t.isConnected&&!t.matches(`:focus-within`)&&t.focus({preventScroll:!0})})})}renderStaleHint(){return!this._error||!this.hasData()?S:b`<div class="stale-hint" role="status">
      Last refresh failed: ${this._error}. Showing earlier data.
    </div>`}renderState(e){return this._loading?b`
        <div class="loading">
          <ha-spinner></ha-spinner>
        </div>
      `:this._error&&!this.hasData()?b`
        <ha-card>
          <div class="error-card">
            <ha-icon icon="mdi:alert-circle"></ha-icon>
            <p>${this._error}</p>
            <button class="retry-btn" @click=${this._loadData}>Retry</button>
          </div>
        </ha-card>
      `:e?b`<div class="empty">${this.emptyMessage}</div>`:S}};z([O({attribute:!1})],B.prototype,`hass`,void 0),z([k()],B.prototype,`_data`,void 0),z([k()],B.prototype,`_loading`,void 0),z([k()],B.prototype,`_error`,void 0),z([O({attribute:!1})],B.prototype,`prefix`,void 0),z([k()],B.prototype,`_cluster`,void 0);var V=o`
  :host {
    display: block;
  }

  .loading {
    display: flex;
    justify-content: center;
    padding: 64px 0;
  }

  .error-card {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 32px;
    text-align: center;
    color: var(--error-color, #db4437);
    --mdc-icon-size: 48px;
  }

  .error-card p {
    margin: 16px 0;
  }

  .retry-btn {
    cursor: pointer;
    padding: 8px 24px;
    border: 1px solid var(--primary-color);
    border-radius: 4px;
    background: transparent;
    color: var(--primary-color);
    font-size: 14px;
  }

  .retry-btn:hover {
    background: var(--primary-color);
    color: var(--text-primary-color, #fff);
  }

  .stale-hint {
    padding: 10px 16px;
    margin-bottom: 16px;
    border-radius: 8px;
    background: rgba(var(--rgb-error-color, 244, 67, 54), 0.1);
    color: var(--error-color, #f44336);
    font-size: 14px;
  }

  .empty {
    text-align: center;
    padding: 64px 16px;
    color: var(--secondary-text-color);
    font-size: 16px;
  }
`,H=o`
  .cluster-section {
    margin-bottom: 24px;
  }

  .cluster-name {
    font-size: 20px;
    font-weight: 500;
    color: var(--primary-text-color);
    margin-bottom: 12px;
  }
`,U=o`
  .filters {
    display: flex;
    gap: 12px;
    margin-bottom: 16px;
    flex-wrap: wrap;
    align-items: center;
  }

  .search-input {
    padding: 8px 12px;
    border: 1px solid var(--divider-color);
    border-radius: 8px;
    background: var(--card-background-color, var(--primary-background-color));
    color: var(--primary-text-color);
    font-size: 14px;
    min-width: 200px;
  }

  .search-input:focus {
    outline: none;
    border-color: var(--primary-color);
  }

  select.filter-select {
    padding: 6px 12px;
    border: 1px solid var(--divider-color);
    border-radius: 8px;
    background: var(--card-background-color, var(--primary-background-color));
    color: var(--primary-text-color);
    font-size: 13px;
  }

  .filter-chip {
    display: inline-flex;
    align-items: center;
    padding: 6px 14px;
    border-radius: 16px;
    font-size: 13px;
    cursor: pointer;
    border: 1px solid var(--divider-color);
    background: transparent;
    color: var(--primary-text-color);
    user-select: none;
    transition:
      background 0.2s,
      border-color 0.2s;
  }

  .filter-chip:hover {
    background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.08);
  }

  .filter-chip[active] {
    background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.15);
    border-color: var(--primary-color);
    color: var(--primary-color);
  }
`,W=o`
  .badge {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 2px 10px;
    border-radius: 12px;
    font-size: 12px;
    font-weight: 500;
    white-space: nowrap;
  }

  .badge-healthy,
  .badge-ready,
  .badge-running,
  .badge-complete,
  .badge-tls,
  .badge-type-loadbalancer {
    background: rgba(var(--rgb-success-color, 76, 175, 80), 0.15);
    color: var(--success-color, #4caf50);
  }

  .badge-unhealthy,
  .badge-not-ready,
  .badge-failed {
    background: rgba(var(--rgb-error-color, 244, 67, 54), 0.15);
    color: var(--error-color, #f44336);
  }

  .badge-unschedulable,
  .badge-condition,
  .badge-pending,
  .badge-degraded,
  .badge-rollout-stalled,
  .badge-plain,
  .badge-type-externalname {
    background: rgba(var(--rgb-warning-color, 255, 152, 0), 0.15);
    color: var(--warning-color, #ff9800);
  }

  .badge-unknown,
  .badge-stopped,
  .badge-suspended {
    background: rgba(var(--rgb-disabled-color, 158, 158, 158), 0.15);
    color: var(--disabled-color, #9e9e9e);
  }

  .badge-succeeded,
  .badge-active,
  .badge-hpa {
    background: rgba(var(--rgb-info-color, 33, 150, 243), 0.15);
    color: var(--info-color, #2196f3);
  }
`,st=o`
  .confirm-overlay {
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background: rgba(0, 0, 0, 0.5);
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 999;
  }

  .confirm-dialog {
    background: var(--card-background-color, #fff);
    border-radius: 12px;
    padding: 24px;
    max-width: 400px;
    width: 90%;
    box-shadow: 0 4px 24px rgba(0, 0, 0, 0.3);
  }

  .confirm-dialog h3 {
    margin: 0 0 12px;
    font-size: 18px;
    color: var(--primary-text-color);
  }

  .confirm-dialog p {
    margin: 0 0 20px;
    color: var(--secondary-text-color);
    font-size: 14px;
  }

  .confirm-dialog .confirm-ref {
    font-family: monospace;
    font-weight: 500;
    color: var(--primary-text-color);
  }

  .confirm-actions {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
  }

  .confirm-actions button {
    padding: 8px 20px;
    border-radius: 4px;
    font-size: 14px;
    cursor: pointer;
    border: 1px solid var(--divider-color);
    background: transparent;
    color: var(--primary-text-color);
  }

  .confirm-actions button:hover {
    background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.08);
  }

  .confirm-actions .delete-action {
    background: var(--error-color, #f44336);
    color: #fff;
    border-color: var(--error-color, #f44336);
  }

  .confirm-actions .delete-action:hover {
    opacity: 0.9;
    background: var(--error-color, #f44336);
  }

  .confirm-actions .delete-action:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }
`,G=o`
  .table-wrapper {
    overflow-x: auto;
  }
`,ct={pods:`mdi:cube-outline`,nodes:`mdi:server`,deployments:`mdi:rocket-launch`,statefulsets:`mdi:database`,daemonsets:`mdi:lan`,cronjobs:`mdi:clock-outline`,jobs:`mdi:briefcase-check`,ingresses:`mdi:earth`,services:`mdi:swap-horizontal`,pvcs:`mdi:harddisk`},lt={pods:`Pods`,nodes:`Nodes`,deployments:`Deployments`,statefulsets:`StatefulSets`,daemonsets:`DaemonSets`,cronjobs:`CronJobs`,jobs:`Jobs`,ingresses:`Ingresses`,services:`Services`,pvcs:`PVCs`},ut={pods:`/pods`,nodes:`/nodes`,deployments:`/workloads?category=deployments`,statefulsets:`/workloads?category=statefulsets`,daemonsets:`/workloads?category=daemonsets`,cronjobs:`/workloads?category=cronjobs`,jobs:`/workloads?category=jobs`,ingresses:`/network?type=Ingress`,services:`/network?type=Services`,pvcs:`/storage`},dt=e=>I(`/workloads`,e.name,`category=jobs&`),ft=e=>I(`/network`,e.name,`type=Certificate&`),pt=e=>I(`/storage`,e.name,`namespace=${encodeURIComponent(e.namespace)}&`),mt={Expired:`Expired`,RenewalOverdue:`Renewal overdue`},ht=class extends B{constructor(...e){super(...e),this._expandedNamespaces=/* @__PURE__ */ new Set,this.loadErrorFallback=`Failed to load cluster data`}async fetchData(){let e=await this.hass.callWS({type:`kubernetes/cluster/overview`});this._data=e}_toggleNamespaces(e){this._expandedNamespaces=rt(this._expandedNamespaces,e)}_navigate(e,t){let n=ut[t];n&&this._go(e,n)}_go(e,t){F(`${this.prefix}${this.clusterTarget(t,e)}`)}_goOnKey(e,t,n){(e.key===`Enter`||e.key===` `)&&(e.preventDefault(),this._go(t,n))}static{this.styles=[V,W,H,G,o`
      .cluster-header {
        display: flex;
        align-items: center;
        gap: 12px;
        margin-bottom: 16px;
        flex-wrap: wrap;
      }

      .cluster-name {
        font-size: 24px;
        font-weight: 500;
        color: var(--primary-text-color);
        margin-bottom: 0;
      }

      .meta-row {
        display: flex;
        align-items: center;
        gap: 16px;
        margin-bottom: 16px;
        font-size: 13px;
        color: var(--secondary-text-color);
        flex-wrap: wrap;
      }

      .meta-item {
        display: flex;
        align-items: center;
        gap: 4px;
        --mdc-icon-size: 16px;
      }

      .refresh-btn {
        cursor: pointer;
        background: none;
        border: none;
        color: var(--primary-color);
        padding: 4px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        --mdc-icon-size: 18px;
      }

      .refresh-btn:hover {
        background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.1);
      }

      .counts-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
        gap: 12px;
        margin-bottom: 20px;
      }

      .count-card {
        padding: 16px;
        border-radius: 12px;
        text-align: center;
        cursor: pointer;
        transition: box-shadow 0.2s;
        --mdc-icon-size: 28px;
      }

      .count-card:hover,
      .count-card:focus-visible {
        box-shadow: 0 0 0 2px var(--primary-color);
        outline: none;
      }

      .count-card ha-icon {
        color: var(--primary-color);
        margin-bottom: 8px;
      }

      .count-value {
        font-size: 28px;
        font-weight: 500;
        color: var(--primary-text-color);
      }

      .count-label {
        font-size: 13px;
        color: var(--secondary-text-color);
        margin-top: 4px;
      }

      .section-header {
        display: flex;
        align-items: center;
        gap: 8px;
        cursor: pointer;
        user-select: none;
        padding: 8px 0;
        font-size: 16px;
        font-weight: 500;
        color: var(--primary-text-color);
        --mdc-icon-size: 20px;
      }

      .section-header:hover {
        color: var(--primary-color);
      }

      .ns-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 13px;
      }

      .ns-table th {
        text-align: left;
        padding: 8px 12px;
        color: var(--secondary-text-color);
        font-weight: 500;
        border-bottom: 1px solid var(--divider-color);
      }

      .ns-table td {
        padding: 6px 12px;
        border-bottom: 1px solid var(--divider-color);
      }

      .ns-table tr:last-child td {
        border-bottom: none;
      }

      ha-card:has(.ns-table) {
        margin: 8px 0 16px;
      }

      .alerts-section {
        margin-top: 16px;
      }

      .alert-card {
        display: flex;
        align-items: flex-start;
        gap: 12px;
        padding: 12px 16px;
        margin-bottom: 8px;
        border-radius: 8px;
        font-size: 14px;
        --mdc-icon-size: 20px;
      }

      .alert-card[role="button"] {
        cursor: pointer;
      }

      .alert-card[role="button"]:hover,
      .alert-card[role="button"]:focus-visible {
        outline: 1px solid var(--divider-color);
      }

      .alert-warning {
        background: rgba(var(--rgb-warning-color, 255, 152, 0), 0.1);
        color: var(--primary-text-color);
      }

      .alert-warning ha-icon {
        color: var(--warning-color, #ff9800);
      }

      .alert-error {
        background: rgba(var(--rgb-error-color, 244, 67, 54), 0.1);
        color: var(--primary-text-color);
      }

      .alert-error ha-icon {
        color: var(--error-color, #f44336);
      }

      .alert-title {
        font-weight: 500;
      }

      .alert-detail {
        font-size: 13px;
        color: var(--secondary-text-color);
        margin-top: 2px;
      }

      .no-alerts {
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 16px;
        border-radius: 8px;
        background: rgba(var(--rgb-success-color, 76, 175, 80), 0.08);
        font-size: 14px;
        --mdc-icon-size: 24px;
      }

      .no-alerts ha-icon {
        color: var(--success-color, #4caf50);
        flex-shrink: 0;
      }

      .no-alerts-text {
        flex: 1;
      }

      .no-alerts-title {
        font-weight: 500;
        color: var(--primary-text-color);
      }

      .no-alerts-detail {
        font-size: 12px;
        color: var(--secondary-text-color);
        margin-top: 2px;
      }

      .alerts-header {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 8px;
        font-size: 16px;
        font-weight: 500;
        color: var(--primary-text-color);
        --mdc-icon-size: 20px;
      }

      .alerts-info-icon {
        color: var(--secondary-text-color);
        cursor: help;
        --mdc-icon-size: 18px;
        position: relative;
      }

      .alerts-info-icon:hover {
        color: var(--primary-color);
      }

      .alerts-tooltip {
        display: none;
        position: absolute;
        bottom: calc(100% + 8px);
        left: 0;
        background: var(--card-background-color, #fff);
        border: 1px solid var(--divider-color);
        border-radius: 8px;
        padding: 12px 16px;
        font-size: 12px;
        font-weight: 400;
        color: var(--secondary-text-color);
        width: 280px;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
        z-index: 10;
        line-height: 1.5;
      }

      .alerts-info-icon:hover .alerts-tooltip {
        display: block;
      }
    `]}render(){let e=this.renderState(!this._data?.clusters.length);return e===S?b`${this.renderStaleHint()}${this._data.clusters.map(e=>this._renderCluster(e))} `:e}_renderCluster(e){let t=e.alerts.nodes_with_pressure.length+e.alerts.degraded_workloads.length+e.alerts.failed_pods.length+e.alerts.restarting_pods.length+e.alerts.failed_jobs.length+e.alerts.certificate_problems.length+e.alerts.pvc_problems.length;return b`
      <div class="cluster-section">
        <div class="cluster-header">
          <span class="cluster-name">${e.cluster_name}</span>
          ${this._renderHealthBadge(e.healthy)}
        </div>

        <div class="meta-row">
          <div class="meta-item">
            <ha-icon icon="mdi:update"></ha-icon>
            <span>Updated ${nt(e.last_update)}</span>
          </div>
          ${e.server_version?b`<div class="meta-item">
                  <ha-icon icon="mdi:kubernetes"></ha-icon>
                  <span>${e.server_version}</span>
                </div>`:S}
          <button class="refresh-btn" @click=${this._loadData} title="Refresh data">
            <ha-icon icon="mdi:refresh"></ha-icon>
          </button>
        </div>

        <div class="counts-grid">
          ${Object.entries(e.counts).map(([t,n])=>b`
              <ha-card
                class="count-card"
                role="button"
                tabindex="0"
                title="Show ${lt[t]||t}"
                @click=${()=>this._navigate(e.entry_id,t)}
                @keydown=${n=>{(n.key===`Enter`||n.key===` `)&&(n.preventDefault(),this._navigate(e.entry_id,t))}}
              >
                <ha-icon icon=${ct[t]||`mdi:help`}></ha-icon>
                <div class="count-value">${n}</div>
                <div class="count-label">${lt[t]||t}</div>
              </ha-card>
            `)}
        </div>

        <div class="alerts-section">
          <div class="alerts-header">
            <ha-icon icon="mdi:bell-outline"></ha-icon>
            <span>Alerts${t>0?` (${t})`:``}</span>
            <span class="alerts-info-icon">
              <ha-icon icon="mdi:information-outline"></ha-icon>
              <div class="alerts-tooltip">
                Alerts monitor your cluster for issues that may need attention: nodes
                experiencing memory, disk, or PID pressure; workloads with fewer ready
                replicas than desired or a stalled rollout; pods in a failed or broken
                state; pods stuck in a restart loop; recently failed Jobs; and
                certificates that are not ready, overdue for renewal or expired; and
                PersistentVolumeClaims that are lost or stuck pending. Click an alert to
                open the matching tab.
              </div>
            </span>
          </div>
          ${t>0?this._renderAlerts(e.entry_id,e.alerts):b`
                  <div class="no-alerts">
                    <ha-icon icon="mdi:check-circle"></ha-icon>
                    <div class="no-alerts-text">
                      <div class="no-alerts-title">No active alerts</div>
                      <div class="no-alerts-detail">
                        All nodes, workloads, and pods are operating normally.
                      </div>
                    </div>
                  </div>
                `}
        </div>

        ${this._renderNamespaceSection(e)}
      </div>
    `}_renderHealthBadge(e){return e===!0?b`<span class="badge badge-healthy">Healthy</span>`:e===!1?b`<span class="badge badge-unhealthy">Unhealthy</span>`:b`<span class="badge badge-unknown">Unknown</span>`}_renderNamespaceSection(e){let t=Object.entries(e.namespaces);if(t.length===0)return S;let n=this._expandedNamespaces.has(e.entry_id);return b`
      <div
        class="section-header"
        role="button"
        tabindex="0"
        @click=${()=>this._toggleNamespaces(e.entry_id)}
        @keydown=${t=>{(t.key===`Enter`||t.key===` `)&&(t.preventDefault(),this._toggleNamespaces(e.entry_id))}}
      >
        <ha-icon icon=${n?`mdi:chevron-down`:`mdi:chevron-right`}></ha-icon>
        <span>Namespaces (${t.length})</span>
      </div>
      ${n?this._renderNamespaceTable(t):S}
    `}_renderNamespaceTable(e){let t=[`pods`,`deployments`,`statefulsets`,`daemonsets`,`cronjobs`,`jobs`,`ingresses`,`services`,`pvcs`];return b`
      <ha-card>
        <div class="table-wrapper">
          <table class="ns-table">
            <thead>
              <tr>
                <th>Namespace</th>
                ${t.map(e=>b`<th>${lt[e]||e}</th>`)}
              </tr>
            </thead>
            <tbody>
              ${e.sort(([e],[t])=>e.localeCompare(t)).map(([e,n])=>b`
                    <tr>
                      <td>${e}</td>
                      ${t.map(e=>b`<td>${n[e]||0}</td>`)}
                    </tr>
                  `)}
            </tbody>
          </table>
        </div>
      </ha-card>
    `}_renderAlerts(e,t){return b`
      ${t.nodes_with_pressure.map(t=>b`
          <div
            class="alert-card alert-warning"
            role="button"
            tabindex="0"
            @click=${()=>this._go(e,I(`/nodes`,t.name))}
            @keydown=${n=>this._goOnKey(n,e,I(`/nodes`,t.name))}
          >
            <ha-icon icon="mdi:server-network-off"></ha-icon>
            <div>
              <div class="alert-title">Node: ${t.name}</div>
              <div class="alert-detail">
                ${t.conditions.map(e=>tt[e]||e).join(`, `)}
              </div>
            </div>
          </div>
        `)}
      ${t.degraded_workloads.map(t=>b`
          <div
            class="alert-card alert-warning"
            role="button"
            tabindex="0"
            @click=${()=>this._go(e,I(`/workloads`,t.name))}
            @keydown=${n=>this._goOnKey(n,e,I(`/workloads`,t.name))}
          >
            <ha-icon icon="mdi:alert"></ha-icon>
            <div>
              <div class="alert-title">${t.type}: ${t.namespace}/${t.name}</div>
              <div class="alert-detail">
                ${t.reason?`Rollout stalled (${t.reason}), `:``}${t.ready}/${t.desired}
                replicas ready
              </div>
            </div>
          </div>
        `)}
      ${t.failed_pods.map(t=>b`
          <div
            class="alert-card alert-error"
            role="button"
            tabindex="0"
            @click=${()=>this._go(e,I(`/pods`,t.name))}
            @keydown=${n=>this._goOnKey(n,e,I(`/pods`,t.name))}
          >
            <ha-icon icon="mdi:alert-octagon"></ha-icon>
            <div>
              <div class="alert-title">Pod: ${t.namespace}/${t.name}</div>
              <div class="alert-detail">Status: ${t.reason}</div>
            </div>
          </div>
        `)}
      ${t.restarting_pods.map(t=>b`
          <div
            class="alert-card alert-warning"
            role="button"
            tabindex="0"
            @click=${()=>this._go(e,I(`/pods`,t.name))}
            @keydown=${n=>this._goOnKey(n,e,I(`/pods`,t.name))}
          >
            <ha-icon icon="mdi:restart-alert"></ha-icon>
            <div>
              <div class="alert-title">Pod: ${t.namespace}/${t.name}</div>
              <div class="alert-detail">
                ${t.restarts}
                restarts${t.last_terminated_reason?`, last: ${t.last_terminated_reason}`:``}${t.last_terminated_exit_code==null?``:` (exit ${t.last_terminated_exit_code})`}
              </div>
            </div>
          </div>
        `)}
      ${t.failed_jobs.map(t=>b`
          <div
            class="alert-card alert-error"
            role="button"
            tabindex="0"
            @click=${()=>this._go(e,dt(t))}
            @keydown=${n=>this._goOnKey(n,e,dt(t))}
          >
            <ha-icon icon="mdi:briefcase-remove-outline"></ha-icon>
            <div>
              <div class="alert-title">Job: ${t.namespace}/${t.name}</div>
              <div class="alert-detail">
                Failed${t.reason?` (${t.reason})`:``}${t.cronjob?`, CronJob ${t.cronjob}`:``},
                ${nt(Date.parse(t.failed_at)/1e3)}
              </div>
            </div>
          </div>
        `)}
      ${t.certificate_problems.map(t=>b`
          <div
            class="alert-card alert-error"
            role="button"
            tabindex="0"
            @click=${()=>this._go(e,ft(t))}
            @keydown=${n=>this._goOnKey(n,e,ft(t))}
          >
            <ha-icon icon="mdi:certificate-outline"></ha-icon>
            <div>
              <div class="alert-title">Certificate: ${t.namespace}/${t.name}</div>
              <div class="alert-detail">
                ${mt[t.reason]??`Not ready (${t.reason})`}${t.not_after?`, not after ${new Date(t.not_after).toLocaleString()}`:``}
              </div>
            </div>
          </div>
        `)}
      ${t.pvc_problems.map(t=>b`
          <div
            class="alert-card alert-error"
            role="button"
            tabindex="0"
            @click=${()=>this._go(e,pt(t))}
            @keydown=${n=>this._goOnKey(n,e,pt(t))}
          >
            <ha-icon icon="mdi:harddisk-remove"></ha-icon>
            <div>
              <div class="alert-title">PVC: ${t.namespace}/${t.name}</div>
              <div class="alert-detail">
                ${t.reason===`Lost`?`Lost: its volume is gone`:`Pending for more than 15 minutes`}${t.storage_class?`, class ${t.storage_class}`:``}
              </div>
            </div>
          </div>
        `)}
    `}};z([k()],ht.prototype,`_expandedNamespaces`,void 0),ht=z([D(`k8s-overview`)],ht);var gt=o`
  .action-btn {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    border: none;
    border-radius: 50%;
    background: transparent;
    cursor: pointer;
    color: var(--secondary-text-color);
    --mdc-icon-size: 18px;
    transition:
      background 0.15s,
      color 0.15s;
  }

  .action-btn:hover {
    background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.1);
    color: var(--primary-color);
  }

  .action-btn[disabled] {
    opacity: 0.4;
    cursor: not-allowed;
  }

  .action-btn.stop:hover,
  .action-btn.delete:hover {
    background: rgba(var(--rgb-error-color, 244, 67, 54), 0.1);
    color: var(--error-color, #f44336);
  }

  .action-btn.start:hover,
  .action-btn.uncordon:hover {
    background: rgba(var(--rgb-success-color, 76, 175, 80), 0.1);
    color: var(--success-color, #4caf50);
  }

  .action-btn.restart:hover,
  .action-btn.suspend:hover,
  .action-btn.cordon:hover,
  .action-btn.drain:hover {
    background: rgba(var(--rgb-warning-color, 255, 152, 0), 0.1);
    color: var(--warning-color, #ff9800);
  }

  .action-error {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 16px;
    margin-bottom: 16px;
    border-radius: 8px;
    background: rgba(var(--rgb-error-color, 244, 67, 54), 0.1);
    color: var(--error-color, #f44336);
    font-size: 14px;
  }

  .action-error .dismiss-btn {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 24px;
    height: 24px;
    border: none;
    border-radius: 50%;
    background: transparent;
    cursor: pointer;
    color: var(--error-color, #f44336);
    --mdc-icon-size: 16px;
    flex-shrink: 0;
  }

  .action-error .dismiss-btn:hover {
    background: rgba(var(--rgb-error-color, 244, 67, 54), 0.15);
  }
`,_t={mirror_pod:`static pod`,daemonset:`DaemonSet`,completed:`finished`,emptydir:`emptyDir data`,unmanaged:`no controller`,home_assistant:`Home Assistant itself`},vt={ignore_daemonsets:!0,delete_emptydir_data:!1,force:!1,timeout:120,wait:!1},yt=[`all`,`ready`,`not-ready`],K=class extends B{constructor(...e){super(...e),this._expandedNodes=/* @__PURE__ */ new Set,this._statusFilter=`all`,this._searchQuery=``,this.tab=`nodes`,this._actionInProgress=/* @__PURE__ */ new Set,this._actionError=null,this._drainTarget=null,this._drainOptions={...vt},this._draining=!1,this._drainResult=null,this.loadErrorFallback=`Failed to load nodes data`}readQuery(){this._statusFilter=R(L(`status`),yt,`all`),this._searchQuery=L(`search`)??``}willUpdate(e){super.willUpdate(e),(e.has(`_statusFilter`)||e.has(`_searchQuery`))&&this._syncQuery({search:this._searchQuery,status:this._statusFilter===`all`?``:this._statusFilter})}async fetchData(){let e=await this.hass.callWS({type:`kubernetes/nodes/list`});this._data=e}_toggleNode(e){this._expandedNodes=rt(this._expandedNodes,e)}_showPods(e,t,n){e.stopPropagation(),F(`${this.prefix}${this.clusterTarget(I(`/pods`,n.name),t)}`)}_getConditions(e){let t=[];return e.memory_pressure&&t.push(`memory_pressure`),e.disk_pressure&&t.push(`disk_pressure`),e.pid_pressure&&t.push(`pid_pressure`),e.network_unavailable&&t.push(`network_unavailable`),t}_getFilteredNodes(e){let t=e;if(this._statusFilter!==`all`&&(t=t.filter(e=>this._statusFilter===`ready`?e.status===`Ready`:e.status!==`Ready`)),this._searchQuery){let e=this._searchQuery.toLowerCase();t=t.filter(t=>t.name.toLowerCase().includes(e)||t.internal_ip.toLowerCase().includes(e)||t.kubelet_version.toLowerCase().includes(e))}return t}async _setSchedulable(e,t,n){let r=`${e}_${t.name}`,i=new Set(this._actionInProgress);i.add(r),this._actionInProgress=i;try{await this.hass.callService(`kubernetes`,n?`uncordon_node`:`cordon_node`,{node_name:t.name,entry_id:e}),await this._loadData()}catch(e){let t=P(e,`Action failed`);this._actionError=`Action failed: ${t}`,console.error(`[k8s-nodes-table] Action failed:`,e)}finally{let e=new Set(this._actionInProgress);e.delete(r),this._actionInProgress=e}}_requestDrain(e,t){this._drainTarget={entry_id:e,node:t.name},this._drainOptions={...vt},this._drainResult=null}_closeDrain(){this._drainTarget=null,this._drainResult=null}async _confirmDrain(){if(!this._drainTarget||this._drainOptions.timeout===null)return;let{entry_id:e,node:t}=this._drainTarget;this._draining=!0;try{let n=(await this.hass.callService(`kubernetes`,`drain_node`,{node_name:t,entry_id:e,...this._drainOptions},void 0,!0,!0))?.response;this._drainResult=n?.[t]??{evicted:[],skipped:[],blocked:[]},await this._loadData()}catch(e){this._actionError=`Drain failed: ${P(e,`Action failed`)}`,this._drainTarget=null}finally{this._draining=!1}}static{this.styles=[gt,V,U,W,st,H,o`
      .node-actions {
        display: flex;
        gap: 4px;
      }

      .drain-option {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 12px;
        font-size: 14px;
        color: var(--primary-text-color);
      }

      .drain-option input[type="number"] {
        width: 80px;
        padding: 4px 8px;
        border: 1px solid var(--divider-color);
        border-radius: 4px;
        background: transparent;
        color: var(--primary-text-color);
      }

      .confirm-actions .drain-action {
        background: var(--warning-color, #ff9800);
        color: #fff;
        border-color: var(--warning-color, #ff9800);
      }

      .drain-section {
        margin-bottom: 12px;
        font-size: 14px;
        color: var(--primary-text-color);
      }

      .drain-section.blocked {
        color: var(--warning-color, #ff9800);
      }

      .drain-section ul {
        margin: 4px 0 0;
        padding-left: 20px;
        max-height: 120px;
        overflow-y: auto;
        font-family: monospace;
        font-size: 13px;
      }

      .node-card {
        margin-bottom: 8px;
        border-radius: 12px;
        overflow: hidden;
      }

      .node-row {
        display: grid;
        grid-template-columns: 1fr auto auto auto auto auto;
        align-items: center;
        gap: 16px;
        padding: 12px 16px;
        cursor: pointer;
        font-size: 14px;
        transition: background 0.15s;
      }

      .node-row:hover {
        background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.04);
      }

      .node-name {
        font-weight: 500;
        display: flex;
        align-items: center;
        gap: 8px;
        --mdc-icon-size: 18px;
      }

      .node-link:hover,
      .node-link:focus-visible {
        color: var(--primary-color);
        text-decoration: underline;
        outline: none;
      }

      .node-ip {
        color: var(--secondary-text-color);
        font-size: 13px;
        font-family: monospace;
      }

      .node-resources {
        display: flex;
        align-items: center;
        gap: 12px;
        font-size: 13px;
        color: var(--secondary-text-color);
        --mdc-icon-size: 16px;
      }

      .node-age {
        font-size: 13px;
        color: var(--secondary-text-color);
      }

      .node-details {
        padding: 0 16px 16px;
      }

      .details-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
        gap: 12px;
      }

      .detail-item {
        display: flex;
        flex-direction: column;
        gap: 2px;
      }

      .detail-label {
        font-size: 12px;
        color: var(--secondary-text-color);
        text-transform: uppercase;
        letter-spacing: 0.5px;
      }

      .detail-value {
        font-size: 14px;
        color: var(--primary-text-color);
      }

      .detail-value.mono {
        font-family: monospace;
      }

      .conditions-row {
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
        margin-top: 8px;
      }

      .resource-bar-container {
        display: flex;
        align-items: center;
        gap: 6px;
      }

      .resource-label {
        font-size: 11px;
        font-weight: 500;
        color: var(--secondary-text-color);
        min-width: 28px;
      }

      .resource-bar {
        width: 60px;
        height: 6px;
        background: var(--divider-color);
        border-radius: 3px;
        overflow: hidden;
      }

      .resource-bar-fill {
        height: 100%;
        border-radius: 3px;
        background: var(--primary-color);
      }

      .resource-bar-fill.bar-warn {
        background: var(--warning-color, #ff9800);
      }

      .node-count {
        font-size: 13px;
        color: var(--secondary-text-color);
        margin-bottom: 8px;
      }

      @media (max-width: 768px) {
        .node-row {
          grid-template-columns: 1fr auto auto;
          gap: 8px;
        }

        .node-ip,
        .node-resources,
        .node-age {
          display: none;
        }
      }
    `]}render(){let e=this.renderState(!this._data?.clusters.length);return e===S?b`
      ${this.renderStaleHint()}
      ${this._actionError?b`
              <div class="action-error">
                <span>${this._actionError}</span>
                <button
                  class="dismiss-btn"
                  @click=${()=>{this._actionError=null}}
                  title="Dismiss"
                >
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
            `:S}
      ${this._renderFilters()}
      ${this.shownClusters(this._data.clusters).map(e=>this._renderCluster(e))}
      ${this._drainTarget?this._renderDrainDialog():S}
    `:e}_renderDrainDialog(){let e=this._drainTarget.node,t=this._drainResult,n=this._drainOptions;return b`
      <div
        class="confirm-overlay"
        tabindex="-1"
        ${this._autofocusOverlay()}
        @click=${this._draining?S:this._closeDrain}
        @keydown=${this._onOverlayKeydown(this._draining?S:this._closeDrain)}
      >
        <div class="confirm-dialog" @click=${e=>e.stopPropagation()}>
          <h3>Drain Node</h3>
          ${t?this._renderDrainResult(e,t):b`
                  <p>
                    Cordon <span class="confirm-ref">${e}</span> and evict its pods.
                    PodDisruptionBudgets are honoured; blocked pods are retried until
                    the timeout.
                  </p>
                  <label class="drain-option">
                    <input
                      type="checkbox"
                      .checked=${n.ignore_daemonsets}
                      ?disabled=${this._draining}
                      @change=${e=>{this._drainOptions={...n,ignore_daemonsets:e.target.checked}}}
                    />
                    Ignore DaemonSet pods
                  </label>
                  <label class="drain-option">
                    <input
                      type="checkbox"
                      .checked=${n.delete_emptydir_data}
                      ?disabled=${this._draining}
                      @change=${e=>{this._drainOptions={...n,delete_emptydir_data:e.target.checked}}}
                    />
                    Evict pods with emptyDir data (the data is lost)
                  </label>
                  <label class="drain-option">
                    <input
                      type="checkbox"
                      .checked=${n.force}
                      ?disabled=${this._draining}
                      @change=${e=>{this._drainOptions={...n,force:e.target.checked}}}
                    />
                    Evict pods without a controller (they are not recreated)
                  </label>
                  <label class="drain-option">
                    <input
                      type="checkbox"
                      .checked=${n.wait}
                      ?disabled=${this._draining}
                      @change=${e=>{this._drainOptions={...n,wait:e.target.checked}}}
                    />
                    Wait until the evicted pods are gone (within the timeout)
                  </label>
                  <label class="drain-option">
                    Timeout
                    <input
                      class="drain-timeout"
                      type="number"
                      min="0"
                      max="3600"
                      .value=${n.timeout===null?``:String(n.timeout)}
                      ?disabled=${this._draining}
                      @input=${e=>{let t=parseInt(e.target.value,10);this._drainOptions={...n,timeout:!isNaN(t)&&t>=0&&t<=3600?t:null}}}
                    />
                    s
                  </label>
                `}
          <div class="confirm-actions">
            ${t?b`<button @click=${this._closeDrain}>Close</button>`:b`
                    <button @click=${this._closeDrain} ?disabled=${this._draining}>
                      Cancel
                    </button>
                    <button
                      class="drain-action"
                      @click=${this._confirmDrain}
                      ?disabled=${this._draining||n.timeout===null}
                    >
                      ${this._draining?`Draining...`:`Drain`}
                    </button>
                  `}
          </div>
        </div>
      </div>
    `}_renderDrainResult(e,t){return b`
      <p>
        <span class="confirm-ref">${e}</span> is cordoned. ${t.evicted.length}
        pod${t.evicted.length===1?``:`s`} evicted.
      </p>
      ${t.blocked.length?b`<div class="drain-section blocked">
              Still blocked by a PodDisruptionBudget:
              <ul>
                ${t.blocked.map(e=>b`<li>${e}</li>`)}
              </ul>
            </div>`:S}
      ${t.terminating?.length?b`<div class="drain-section blocked terminating">
              Still terminating after the timeout:
              <ul>
                ${t.terminating.map(e=>b`<li>${e}</li>`)}
              </ul>
            </div>`:S}
      ${t.evicted.length?b`<div class="drain-section">
              Evicted:
              <ul>
                ${t.evicted.map(e=>b`<li>${e}</li>`)}
              </ul>
            </div>`:S}
      ${t.skipped.length?b`<div class="drain-section">
              Skipped:
              <ul>
                ${t.skipped.map(e=>b`<li>${e.pod} (${_t[e.reason]??e.reason})</li>`)}
              </ul>
            </div>`:S}
    `}_renderFilters(){return b`
      <div class="filters">
        ${this.renderClusterFilter()}
        <input
          class="search-input"
          type="text"
          placeholder="Search nodes..."
          .value=${this._searchQuery}
          @input=${e=>{this._searchQuery=e.target.value}}
        />
        ${yt.map(e=>b`
            <button
              class="filter-chip"
              ?active=${this._statusFilter===e}
              @click=${()=>{this._statusFilter=e}}
            >
              ${e===`all`?`All`:e===`ready`?`Ready`:`Not Ready`}
            </button>
          `)}
      </div>
    `}_renderCluster(e){let t=this._getFilteredNodes(e.nodes),n=e.nodes.filter(e=>e.status===`Ready`).length;return b`
      <div class="cluster-section">
        ${this._data.clusters.length>1?b`<div class="cluster-name">${e.cluster_name}</div>`:S}

        <div class="node-count">
          ${n}/${e.nodes.length} nodes ready
          ${t.length===e.nodes.length?S:b` &middot; showing ${t.length}`}
        </div>

        ${t.length===0?b`<div class="empty">No nodes match your filters.</div>`:t.map(t=>this._renderNode(e.entry_id,t))}
      </div>
    `}_renderNode(e,t){let n=`${e}_${t.name}`,r=this._expandedNodes.has(n),i=this._getConditions(t),a=t.cpu_usage_millicores!=null&&t.memory_usage_mib!=null,o=t.cpu_cores*1e3,s=a?Math.round(t.cpu_usage_millicores/o*100):0,c=a?t.memory_usage_mib/1024:0,l=a?Math.round(c/t.memory_capacity_gib*100):0;return b`
      <ha-card class="node-card">
        <div
          class="node-row"
          role="button"
          tabindex="0"
          @click=${()=>this._toggleNode(n)}
          @keydown=${e=>{e.target===e.currentTarget&&(e.key===`Enter`||e.key===` `)&&(e.preventDefault(),this._toggleNode(n))}}
        >
          <div class="node-name">
            <ha-icon
              icon=${r?`mdi:chevron-down`:`mdi:chevron-right`}
            ></ha-icon>
            <span
              class="node-link"
              role="button"
              tabindex="0"
              title="Show pods on this node"
              @click=${n=>this._showPods(n,e,t)}
              @keydown=${n=>{(n.key===`Enter`||n.key===` `)&&(n.preventDefault(),this._showPods(n,e,t))}}
              >${t.name}</span
            >
            ${t.schedulable?S:b`<span class="badge badge-unschedulable">Unschedulable</span>`}
            ${i.length>0?b`<span class="badge badge-condition"
                    >${i.length}
                    condition${i.length>1?`s`:``}</span
                  >`:S}
          </div>
          <span
            class="badge ${t.status===`Ready`?`badge-ready`:`badge-not-ready`}"
          >
            ${t.status}
          </span>
          <span class="node-ip">${t.internal_ip}</span>
          <div class="node-resources">
            ${a?b`
                    <div class="resource-bar-container" title="CPU usage">
                      <span class="resource-label">CPU</span>
                      <div class="resource-bar">
                        <div
                          class="resource-bar-fill ${s>80?`bar-warn`:``}"
                          style="width: ${Math.min(s,100)}%"
                        ></div>
                      </div>
                      <span>${s}%</span>
                    </div>
                    <div class="resource-bar-container" title="Memory usage">
                      <span class="resource-label">MEM</span>
                      <div class="resource-bar">
                        <div
                          class="resource-bar-fill ${l>80?`bar-warn`:``}"
                          style="width: ${Math.min(l,100)}%"
                        ></div>
                      </div>
                      <span>${l}%</span>
                    </div>
                  `:b`<span
                    >${t.cpu_cores} CPU &middot; ${t.memory_capacity_gib}
                    GiB</span
                  >`}
          </div>
          <span class="node-age">${N(t.creation_timestamp)}</span>
          ${M(this.hass)?b`<div class="node-actions">
                  <button
                    class="action-btn ${t.schedulable?`cordon`:`uncordon`}"
                    title=${t.schedulable?`Cordon (stop scheduling new pods)`:`Uncordon`}
                    ?disabled=${this._actionInProgress.has(n)}
                    @click=${n=>{n.stopPropagation(),this._setSchedulable(e,t,!t.schedulable)}}
                  >
                    <ha-icon
                      icon=${t.schedulable?`mdi:server-off`:`mdi:server`}
                    ></ha-icon>
                  </button>
                  <button
                    class="action-btn drain"
                    title="Drain (cordon and evict pods)"
                    @click=${n=>{n.stopPropagation(),this._requestDrain(e,t)}}
                  >
                    <ha-icon icon="mdi:tray-arrow-up"></ha-icon>
                  </button>
                </div>`:b`<div class="node-actions"></div>`}
        </div>
        ${r?this._renderNodeDetails(t,i):S}
      </ha-card>
    `}_renderNodeDetails(e,t){let n=e.cpu_usage_millicores!=null&&e.memory_usage_mib!=null,r=n?Math.round(e.memory_usage_mib/1024*100)/100:null;return b`
      <div class="node-details">
        <div class="details-grid">
          <div class="detail-item">
            <span class="detail-label">Internal IP</span>
            <span class="detail-value mono">${e.internal_ip}</span>
          </div>
          <div class="detail-item">
            <span class="detail-label">External IP</span>
            <span class="detail-value mono">${e.external_ip}</span>
          </div>
          <div class="detail-item">
            <span class="detail-label">CPU Cores</span>
            <span class="detail-value">${e.cpu_cores}</span>
          </div>
          ${n?b`
                  <div class="detail-item">
                    <span class="detail-label">CPU Usage</span>
                    <span class="detail-value"
                      >${e.cpu_usage_millicores}m / ${e.cpu_cores*1e3}m</span
                    >
                  </div>
                `:S}
          <div class="detail-item">
            <span class="detail-label">Memory Capacity</span>
            <span class="detail-value">${e.memory_capacity_gib} GiB</span>
          </div>
          <div class="detail-item">
            <span class="detail-label">Memory Allocatable</span>
            <span class="detail-value">${e.memory_allocatable_gib} GiB</span>
          </div>
          ${n?b`
                  <div class="detail-item">
                    <span class="detail-label">Memory Usage</span>
                    <span class="detail-value"
                      >${r} / ${e.memory_capacity_gib} GiB</span
                    >
                  </div>
                `:S}
          <div class="detail-item">
            <span class="detail-label">OS Image</span>
            <span class="detail-value">${e.os_image}</span>
          </div>
          <div class="detail-item">
            <span class="detail-label">Kernel</span>
            <span class="detail-value mono">${e.kernel_version}</span>
          </div>
          <div class="detail-item">
            <span class="detail-label">Container Runtime</span>
            <span class="detail-value">${e.container_runtime}</span>
          </div>
          <div class="detail-item">
            <span class="detail-label">Kubelet Version</span>
            <span class="detail-value mono">${e.kubelet_version}</span>
          </div>
          <div class="detail-item">
            <span class="detail-label">Schedulable</span>
            <span class="detail-value">${e.schedulable?`Yes`:`No`}</span>
          </div>
          <div class="detail-item">
            <span class="detail-label">Created</span>
            <span class="detail-value">${e.creation_timestamp}</span>
          </div>
        </div>
        ${t.length>0?b`
                <div class="conditions-row">
                  ${t.map(e=>b`
                      <span class="badge badge-condition">
                        ${tt[e]||e}
                      </span>
                    `)}
                </div>
              `:S}
      </div>
    `}};z([k()],K.prototype,`_expandedNodes`,void 0),z([k()],K.prototype,`_statusFilter`,void 0),z([k()],K.prototype,`_searchQuery`,void 0),z([k()],K.prototype,`_actionInProgress`,void 0),z([k()],K.prototype,`_actionError`,void 0),z([k()],K.prototype,`_drainTarget`,void 0),z([k()],K.prototype,`_drainOptions`,void 0),z([k()],K.prototype,`_draining`,void 0),z([k()],K.prototype,`_drainResult`,void 0),K=z([D(`k8s-nodes-table`)],K);var bt=`https://github.com/tibuntu/homeassistant-kubernetes/blob/main/docs/RBAC.md`;function xt(e){return e.map(e=>b`<div>${e.type}: ${e.status}${e.reason?b` (${e.reason})`:``}</div>`)}function St(e,t){return e.events_error===`forbidden`?b`<div class="inline-error events-forbidden">
      The integration's ServiceAccount needs <code>get</code> and <code>list</code> on
      <code>events</code> — see the
      <a href=${bt} target="_blank" rel="noreferrer">RBAC docs</a>.
    </div>`:e.events_error?b`<div class="inline-error">Failed to load events.</div>`:e.events.length?b`
    <table class="detail-table events-table">
      <thead>
        <tr>
          <th>Type</th>
          <th>Reason</th>
          <th>Age</th>
          <th>Count</th>
          <th>Message</th>
        </tr>
      </thead>
      <tbody>
        ${e.events.map(e=>b`
            <tr>
              <td class=${e.type===`Warning`?`event-warning`:``}>
                ${e.type??`-`}
              </td>
              <td>${e.reason??`-`}</td>
              <td>${e.timestamp?N(e.timestamp):`-`}</td>
              <td>${e.count}</td>
              <td class="detail-message">${e.message??``}</td>
            </tr>
          `)}
      </tbody>
    </table>
  `:b`<div class="detail-note">No events recorded for this ${t}.</div>`}var Ct=o`
  .confirm-dialog.detail-dialog {
    max-width: 860px;
    max-height: 85vh;
    overflow-y: auto;
  }

  .detail-section {
    margin-bottom: 16px;
  }

  .detail-section h4 {
    margin: 0 0 8px;
    font-size: 14px;
  }

  .detail-summary {
    display: grid;
    grid-template-columns: max-content 1fr;
    gap: 4px 16px;
    font-size: 13px;
    margin: 0;
  }

  .detail-summary dt {
    color: var(--secondary-text-color);
  }

  .detail-summary dd {
    margin: 0;
    word-break: break-all;
  }

  .detail-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }

  .detail-table th,
  .detail-table td {
    text-align: left;
    padding: 4px 8px;
    vertical-align: top;
    border-bottom: 1px solid var(--divider-color);
  }

  .detail-table .detail-message {
    color: var(--secondary-text-color);
    word-break: break-word;
  }

  .detail-table .event-warning {
    color: var(--warning-color, #ff9800);
    font-weight: 500;
  }

  .detail-note {
    font-size: 12px;
    color: var(--secondary-text-color);
    margin-bottom: 8px;
  }

  .inline-error {
    padding: 10px 16px;
    margin-bottom: 12px;
    border-radius: 8px;
    background: rgba(var(--rgb-error-color, 244, 67, 54), 0.1);
    color: var(--error-color, #f44336);
    font-size: 14px;
  }

  .inline-error a {
    color: inherit;
  }
`,wt=e=>!!e.problem||e.phase===`Failed`||e.phase===`Unknown`,q=e=>e.problem&&e.problem_reason?e.problem_reason:e.phase,Tt=e=>e.state?e.reason?`${e.state}: ${e.reason}`:e.state:`-`,Et=[100,500,2e3],Dt={Running:`badge-running`,Succeeded:`badge-succeeded`,Pending:`badge-pending`,Failed:`badge-failed`,Unknown:`badge-unknown`},Ot=[{key:`ready`,label:`Ready`},{key:`restarts`,label:`Restarts`},{key:`cpu`,label:`CPU`},{key:`memory`,label:`Memory`},{key:`node`,label:`Node`},{key:`ip`,label:`IP`},{key:`owner`,label:`Owner`},{key:`age`,label:`Age`}],kt=new Set(Ot.map(e=>e.key)),At=`k8s-pods-columns`,J=`__problems`,jt=`k8s-pods-columns-usage`,Mt=`k8s-pods-log-wrap`,Nt=5e3;function Pt(){try{return localStorage.getItem(Mt)!==`0`}catch{return!0}}function Ft(e){try{localStorage.setItem(Mt,e?`1`:`0`)}catch{}}var It=[`namespace`,`name`,`phase`,`restarts`,`cpu`,`memory`,`node_name`,`age`];function Lt(e){return e===`problems`?J:e&&Object.hasOwn(Dt,e)?e:`all`}function Rt(){try{let e=localStorage.getItem(At);if(e){let t=JSON.parse(e).filter(e=>kt.has(e));if(t.length){let e=new Set(t);return localStorage.getItem(jt)||(e.add(`cpu`),e.add(`memory`),zt(e)),e}}}catch{}return new Set(kt)}function zt(e){try{localStorage.setItem(At,JSON.stringify([...e])),localStorage.setItem(jt,`1`)}catch{}}var Y=class extends B{constructor(...e){super(...e),this._searchQuery=``,this._phaseFilter=`all`,this._namespaceFilter=`all`,this._sortField=`name`,this._sortAsc=!0,this._filteredByCluster=/* @__PURE__ */ new Map,this.tab=`pods`,this._deleteConfirm=null,this._deleting=!1,this._visibleColumns=Rt(),this._columnMenuOpen=!1,this._actionError=null,this._logsTarget=null,this._logsContainer=``,this._logsTail=500,this._logsPrevious=!1,this._logsResult=null,this._logsLoading=!1,this._logsError=null,this._logsCopied=!1,this._logsWrap=Pt(),this._logsAuto=!1,this._logsQuery=``,this._logsStick=!0,this._logsRequest=0,this._detailTarget=null,this._detail=null,this._detailLoading=!1,this._detailError=null,this._detailRequest=0,this.loadErrorFallback=`Failed to load pods data`,this._boundCloseMenu=()=>{this._columnMenuOpen=!1}}readQuery(){this._searchQuery=L(`search`)??``,this._phaseFilter=Lt(L(`phase`)),this._namespaceFilter=L(`namespace`)||`all`,this._sortField=R(L(`sort`),It,`name`),this._sortAsc=L(`dir`)!==`desc`}connectedCallback(){super.connectedCallback(),document.addEventListener(`click`,this._boundCloseMenu)}disconnectedCallback(){super.disconnectedCallback(),document.removeEventListener(`click`,this._boundCloseMenu),this._setLogsAuto(!1)}async fetchData(){let e=await this.hass.callWS({type:`kubernetes/pods/list`});this._data=e}_getNamespaces(e){return[...new Set(e.map(e=>e.namespace))].sort()}_getFilteredPods(e){let t=e;if(this._phaseFilter===J?t=t.filter(wt):this._phaseFilter!==`all`&&(t=t.filter(e=>e.phase===this._phaseFilter)),this._namespaceFilter!==`all`&&(t=t.filter(e=>e.namespace===this._namespaceFilter)),this._searchQuery){let e=this._searchQuery.toLowerCase();t=t.filter(t=>t.name.toLowerCase().includes(e)||t.namespace.toLowerCase().includes(e)||t.node_name.toLowerCase().includes(e)||t.owner_name.toLowerCase().includes(e))}return t=[...t].sort((e,t)=>{let n,r,i=this._sortField;if(i===`restarts`)n=e.restart_count,r=t.restart_count;else if(i===`cpu`||i===`memory`){let a=i===`cpu`?`cpu_usage`:`memory_usage`;n=e[a]??-1,r=t[a]??-1}else i===`age`?(n=e.creation_timestamp||``,r=t.creation_timestamp||``):i===`phase`?(n=q(e),r=q(t)):(n=e[i]||``,r=t[i]||``);let a=n<r?-1:+(n>r);return this._sortAsc?a:-a})}_handleSort(e){this._sortField===e?this._sortAsc=!this._sortAsc:(this._sortField=e,this._sortAsc=!0)}_requestDelete(e,t){this._deleteConfirm={entry_id:e,pod_name:t.name,namespace:t.namespace}}_cancelDelete(){this._deleteConfirm=null}async _confirmDelete(){if(this._deleteConfirm){this._deleting=!0;try{await this.hass.callWS({type:`kubernetes/pods/delete`,entry_id:this._deleteConfirm.entry_id,pod_name:this._deleteConfirm.pod_name,namespace:this._deleteConfirm.namespace}),this._deleteConfirm=null,await this._loadData()}catch(e){this._actionError=P(e,`Failed to delete pod`),this._deleteConfirm=null}finally{this._deleting=!1}}}async _openDetail(e,t,n){this._detailTarget={entry_id:e,pod_name:t.name,namespace:t.namespace,pod:t,logsEnabled:n},this._detail=null,this._detailError=null,this._detailLoading=!0;let r=++this._detailRequest;try{let n=await this.hass.callWS({type:`kubernetes/pods/describe`,entry_id:e,pod_name:t.name,namespace:t.namespace});r===this._detailRequest&&(this._detail=n)}catch(e){r===this._detailRequest&&(this._detailError=P(e,`Failed to load pod details`))}finally{r===this._detailRequest&&(this._detailLoading=!1)}}_closeDetail(){this._detailTarget=null,this._detailRequest++}_openLogsFromDetail(e){let t=this._detail?.pod.containers.find(e=>!e.init&&e.restart_count>0),n=e.pod.restart_count>0;this._closeDetail(),this._openLogs(e.entry_id,e.pod,{previous:n,container:n?t?.name:void 0})}_openLogs(e,t,n={}){let r=t.containers??[];this._logsTarget={entry_id:e,pod_name:t.name,namespace:t.namespace,containers:r},this._logsContainer=n.container??r[0]??``,this._logsPrevious=n.previous??!1,this._logsResult=null,this._logsQuery=``,this._logsStick=!0,this._fetchLogs(!0)}_closeLogs(){this._logsTarget=null,this._logsRequest++,this._setLogsAuto(!1)}_stopLogsTimer(){clearInterval(this._logsTimer),this._logsTimer=void 0}_setLogsAuto(e){this._logsAuto=e,this._stopLogsTimer(),e&&(this._logsTimer=setInterval(()=>{!document.hidden&&!this._logsLoading&&this._fetchLogs(!1)},Nt))}async _fetchLogs(e=!0){let t=this._logsTarget;if(!t)return;let n=++this._logsRequest;this._logsLoading=!0,this._logsError=null,e&&(this._logsCopied=!1);try{let e=await this.hass.callWS({type:`kubernetes/pods/logs`,entry_id:t.entry_id,pod_name:t.pod_name,namespace:t.namespace,...this._logsContainer?{container:this._logsContainer}:{},tail_lines:this._logsTail,previous:this._logsPrevious});if(n!==this._logsRequest)return;this._logsResult=e}catch(e){if(n!==this._logsRequest)return;this._logsResult=null,this._setLogsAuto(!1),this._logsError={message:P(e,`Failed to fetch logs`),forbidden:typeof e==`object`&&!!e&&`code`in e&&e.code===`forbidden`}}finally{n===this._logsRequest&&(this._logsLoading=!1)}}_setLogsOption(e){e(),this._fetchLogs()}async _copyLogs(){if(this._logsResult)try{await navigator.clipboard.writeText(this._logsResult.logs),this._logsCopied=!0}catch{}}_downloadLogs(){let e=this._logsTarget;if(!e||!this._logsResult)return;let t=this._logsContainer?`${e.pod_name}-${this._logsContainer}`:e.pod_name,n=URL.createObjectURL(new Blob([this._logsResult.logs],{type:`text/plain`})),r=document.createElement(`a`);r.href=n,r.download=`${t}.log`,r.click(),setTimeout(()=>URL.revokeObjectURL(n))}willUpdate(e){if(super.willUpdate(e),this._data&&this._namespaceFilter!==`all`){let e=this.shownClusters(this._data.clusters).flatMap(e=>this._getNamespaces(e.pods));e.length&&!e.includes(this._namespaceFilter)&&(this._namespaceFilter=`all`)}let t=[`_searchQuery`,`_phaseFilter`,`_namespaceFilter`,`_sortField`,`_sortAsc`];if((e.has(`_data`)||t.some(t=>e.has(t)))&&(this._filteredByCluster=new Map((this._data?.clusters??[]).map(e=>[e.entry_id,this._getFilteredPods(e.pods)]))),t.some(t=>e.has(t))&&this._syncQuery({search:this._searchQuery,namespace:this._namespaceFilter===`all`?``:this._namespaceFilter,phase:this._phaseFilter===`all`?``:this._phaseFilter===J?`problems`:this._phaseFilter,sort:this._sortField===`name`?``:this._sortField,dir:this._sortAsc?``:`desc`}),e.has(`_logsResult`)){let e=this.renderRoot?.querySelector(`.logs-output`);this._logsStick=!e||e.scrollHeight-e.scrollTop-e.clientHeight<8}}updated(e){if(super.updated(e),e.has(`_logsResult`)&&this._logsResult&&this._logsStick){let e=this.renderRoot.querySelector(`.logs-output`);e&&(e.scrollTop=e.scrollHeight)}}_sortHeader(e,t){let n=this._sortIcon(e);return b`<th aria-sort=${this._sortField===e?this._sortAsc?`ascending`:`descending`:`none`}>
      <button class="sort-btn" @click=${()=>this._handleSort(e)}>
        ${t} ${n?b`<ha-icon icon=${n}></ha-icon>`:S}
      </button>
    </th>`}_sortIcon(e){return this._sortField===e?this._sortAsc?`mdi:arrow-up`:`mdi:arrow-down`:``}static{this.styles=[gt,V,U,W,st,G,H,Ct,o`
      .pod-count {
        font-size: 13px;
        color: var(--secondary-text-color);
        margin-bottom: 8px;
      }

      .pods-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 13px;
      }

      .pods-table th {
        text-align: left;
        padding: 10px 12px;
        color: var(--secondary-text-color);
        font-weight: 500;
        border-bottom: 2px solid var(--divider-color);
        user-select: none;
        white-space: nowrap;
        --mdc-icon-size: 14px;
      }

      .sort-btn {
        font: inherit;
        color: inherit;
        background: none;
        border: none;
        padding: 0;
        width: 100%;
        text-align: left;
        cursor: pointer;
      }

      .sort-btn:hover {
        color: var(--primary-color);
      }

      .sort-btn:focus-visible {
        outline: 2px solid var(--primary-color);
        outline-offset: 2px;
      }

      .pods-table th ha-icon {
        vertical-align: middle;
        margin-left: 2px;
      }

      .pods-table td {
        padding: 8px 12px;
        border-bottom: 1px solid var(--divider-color);
        vertical-align: middle;
      }

      .pods-table tr:last-child td {
        border-bottom: none;
      }

      .pods-table tr:hover td {
        background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.04);
      }

      .mono {
        font-family: monospace;
      }

      .pod-name {
        font-weight: 500;
        word-break: break-all;
      }

      .pod-link {
        cursor: pointer;
      }

      .pod-link:hover,
      .pod-link:focus-visible {
        color: var(--primary-color);
        text-decoration: underline;
        outline: none;
      }

      .owner-info {
        font-size: 12px;
        color: var(--secondary-text-color);
      }

      .restart-warn {
        color: var(--warning-color, #ff9800);
        font-weight: 500;
      }

      .col-actions {
        width: 40px;
        min-width: 40px;
      }

      .row-actions {
        display: flex;
        align-items: center;
      }

      .confirm-dialog.logs-dialog {
        max-width: 960px;
      }

      .logs-controls {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        margin-bottom: 12px;
      }

      .logs-previous,
      .logs-opt {
        display: flex;
        align-items: center;
        gap: 6px;
        font-size: 13px;
        color: var(--primary-text-color);
        cursor: pointer;
      }

      .logs-output {
        margin: 0 0 12px;
        padding: 12px;
        height: 60vh;
        overflow: auto;
        border-radius: 8px;
        background: var(--secondary-background-color, #f5f5f5);
        color: var(--primary-text-color);
        font-family: monospace;
        font-size: 12px;
        white-space: pre;
      }

      .logs-output.wrap {
        white-space: pre-wrap;
        overflow-wrap: anywhere;
      }

      .logs-match-count {
        font-size: 13px;
        color: var(--secondary-text-color);
      }

      .logs-note {
        font-size: 12px;
        color: var(--secondary-text-color);
        margin-bottom: 8px;
      }

      .column-menu-wrapper {
        position: relative;
        margin-left: auto;
      }

      .column-toggle-btn {
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 6px;
        border: 1px solid var(--divider-color);
        border-radius: 8px;
        background: transparent;
        color: var(--secondary-text-color);
        cursor: pointer;
        --mdc-icon-size: 18px;
      }

      .column-toggle-btn:hover {
        color: var(--primary-color);
        border-color: var(--primary-color);
      }

      .column-menu {
        position: absolute;
        top: 100%;
        right: 0;
        margin-top: 4px;
        background: var(--card-background-color, #fff);
        border: 1px solid var(--divider-color);
        border-radius: 8px;
        padding: 8px 0;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
        z-index: 10;
        min-width: 140px;
      }

      .column-option {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 6px 14px;
        font-size: 13px;
        color: var(--primary-text-color);
        cursor: pointer;
        white-space: nowrap;
      }

      .column-option:hover {
        background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.06);
      }

      .column-option input[type="checkbox"] {
        accent-color: var(--primary-color);
      }
    `]}render(){let e=this.renderState(!this._data?.clusters.length);return e===S?b`
      ${this.renderStaleHint()}
      ${this._actionError?b`
              <div class="action-error">
                <span>${this._actionError}</span>
                <button
                  class="dismiss-btn"
                  @click=${()=>{this._actionError=null}}
                  title="Dismiss"
                >
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
            `:S}
      ${this._renderFilters()}
      ${this.shownClusters(this._data.clusters).map(e=>this._renderCluster(e))}
      ${this._deleteConfirm?this._renderDeleteDialog():S}
      ${this._detailTarget?this._renderDetailDialog():S}
      ${this._logsTarget?this._renderLogsDialog():S}
    `:e}_renderFilters(){let e=this.shownClusters(this._data.clusters).flatMap(e=>e.pods),t=this._getNamespaces(e),n=[...new Set(e.map(e=>e.phase))].sort();return b`
      <div class="filters">
        ${this.renderClusterFilter()}
        <input
          class="search-input"
          type="text"
          placeholder="Search pods..."
          .value=${this._searchQuery}
          @input=${e=>{this._searchQuery=e.target.value}}
        />

        <select
          class="filter-select"
          .value=${this._namespaceFilter}
          @change=${e=>{this._namespaceFilter=e.target.value}}
        >
          <option value="all">All namespaces</option>
          ${t.map(e=>b`<option value=${e} ?selected=${e===this._namespaceFilter}>${e}</option>`)}
        </select>

        <button
          class="filter-chip"
          ?active=${this._phaseFilter===`all`}
          @click=${()=>{this._phaseFilter=`all`}}
        >
          All
        </button>
        ${n.map(e=>b`
            <button
              class="filter-chip"
              ?active=${this._phaseFilter===e}
              @click=${()=>{this._phaseFilter=e}}
            >
              ${e}
            </button>
          `)}
        <button
          class="filter-chip"
          ?active=${this._phaseFilter===J}
          @click=${()=>{this._phaseFilter=J}}
        >
          Problems (${e.filter(wt).length})
        </button>
        ${this._renderColumnMenu()}
      </div>
    `}_renderCluster(e){let t=this._filteredByCluster.get(e.entry_id)??[];return b`
      <div class="cluster-section">
        ${this._data.clusters.length>1?b`<div class="cluster-name">${e.cluster_name}</div>`:S}

        <div class="pod-count">${t.length}/${e.pods.length} pods</div>

        ${t.length===0?b`<div class="empty">No pods match your filters.</div>`:b`
                <ha-card>
                  <div class="table-wrapper">
                    <table class="pods-table">
                      <thead>
                        <tr>
                          ${this._sortHeader(`namespace`,`Namespace`)}
                          ${this._sortHeader(`name`,`Name`)}
                          ${this._sortHeader(`phase`,`Status`)}
                          ${this._colVisible(`ready`)?b`<th>Ready</th>`:S}
                          ${this._colVisible(`restarts`)?this._sortHeader(`restarts`,`Restarts`):S}
                          ${this._colVisible(`cpu`)?this._sortHeader(`cpu`,`CPU`):S}
                          ${this._colVisible(`memory`)?this._sortHeader(`memory`,`Memory`):S}
                          ${this._colVisible(`node`)?this._sortHeader(`node_name`,`Node`):S}
                          ${this._colVisible(`ip`)?b`<th>IP</th>`:S}
                          ${this._colVisible(`owner`)?b`<th>Owner</th>`:S}
                          ${this._colVisible(`age`)?this._sortHeader(`age`,`Age`):S}
                          <th class="col-actions"></th>
                        </tr>
                      </thead>
                      <tbody>
                        ${t.map(t=>this._renderPodRow(e,t))}
                      </tbody>
                    </table>
                  </div>
                </ha-card>
              `}
      </div>
    `}_colVisible(e){return this._visibleColumns.has(e)}_toggleColumn(e){this._visibleColumns=rt(this._visibleColumns,e),zt(this._visibleColumns)}_renderColumnMenu(){return b`
      <div class="column-menu-wrapper">
        <button
          class="column-toggle-btn"
          title="Toggle columns"
          @click=${e=>{e.stopPropagation(),this._columnMenuOpen=!this._columnMenuOpen}}
        >
          <ha-icon icon="mdi:table-column"></ha-icon>
        </button>
        ${this._columnMenuOpen?b`
                <div class="column-menu" @click=${e=>e.stopPropagation()}>
                  ${Ot.map(e=>b`
                      <label class="column-option">
                        <input
                          type="checkbox"
                          .checked=${this._visibleColumns.has(e.key)}
                          @change=${()=>this._toggleColumn(e.key)}
                        />
                        ${e.label}
                      </label>
                    `)}
                </div>
              `:S}
      </div>
    `}_usage(e,t,n){return e.metrics_available&&t!==void 0?n(t):`-`}_renderPodRow(e,t){let n=e.entry_id,r=t.problem&&t.problem_reason?`badge-failed`:Dt[t.phase]||`badge-unknown`;return b`
      <tr>
        <td>${t.namespace}</td>
        <td class="pod-name">
          <span
            class="pod-link"
            role="button"
            tabindex="0"
            title="Show details and events"
            @click=${()=>this._openDetail(n,t,!!e.pod_logs_enabled)}
            @keydown=${r=>{(r.key===`Enter`||r.key===` `)&&(r.preventDefault(),this._openDetail(n,t,!!e.pod_logs_enabled))}}
            >${t.name}</span
          >
        </td>
        <td><span class="badge ${r}">${q(t)}</span></td>
        ${this._colVisible(`ready`)?b`<td>${t.ready_containers}/${t.total_containers}</td>`:S}
        ${this._colVisible(`restarts`)?b`<td class=${t.restart_count>5?`restart-warn`:``}>${t.restart_count}</td>`:S}
        ${this._colVisible(`cpu`)?b`<td>${this._usage(e,t.cpu_usage,it)}</td>`:S}
        ${this._colVisible(`memory`)?b`<td>${this._usage(e,t.memory_usage,at)}</td>`:S}
        ${this._colVisible(`node`)?b`<td>${t.node_name}</td>`:S}
        ${this._colVisible(`ip`)?b`<td class="mono">${t.pod_ip}</td>`:S}
        ${this._colVisible(`owner`)?b`<td>${t.owner_kind===`N/A`?b`<span class="owner-info">-</span>`:b`<span class="owner-info">${t.owner_kind}/${t.owner_name}</span>`}</td>`:S}
        ${this._colVisible(`age`)?b`<td>${N(t.creation_timestamp)}</td>`:S}
        <td>
          ${M(this.hass)?b`<div class="row-actions">
                  ${e.pod_logs_enabled?b`<button
                          class="action-btn logs"
                          title="Show logs"
                          @click=${()=>this._openLogs(n,t)}
                        >
                          <ha-icon icon="mdi:text-box-outline"></ha-icon>
                        </button>`:S}
                  <button
                    class="action-btn delete"
                    title="Delete pod"
                    @click=${()=>this._requestDelete(n,t)}
                  >
                    <ha-icon icon="mdi:delete-outline"></ha-icon>
                  </button>
                </div>`:S}
        </td>
      </tr>
    `}_renderDeleteDialog(){let e=this._deleteConfirm;return b`
      <div
        class="confirm-overlay"
        tabindex="-1"
        ${this._autofocusOverlay()}
        @click=${this._deleting?S:this._cancelDelete}
        @keydown=${this._onOverlayKeydown(this._deleting?S:this._cancelDelete)}
      >
        <div class="confirm-dialog" @click=${e=>e.stopPropagation()}>
          <h3>Delete Pod</h3>
          <p>
            Are you sure you want to delete
            <span class="confirm-ref">${e.namespace}/${e.pod_name}</span>?
            This action cannot be undone.
          </p>
          <div class="confirm-actions">
            <button @click=${this._cancelDelete} ?disabled=${this._deleting}>
              Cancel
            </button>
            <button
              class="delete-action"
              @click=${this._confirmDelete}
              ?disabled=${this._deleting}
            >
              ${this._deleting?`Deleting...`:`Delete`}
            </button>
          </div>
        </div>
      </div>
    `}_renderContainerRow(e){let t=e.state.message||e.last_state.message,n=e.last_state;return b`
      <tr>
        <td>
          ${e.name}${e.init?b` <span class="owner-info">(init)</span>`:S}
        </td>
        <td class="mono">${e.image}</td>
        <td>${e.ready?`yes`:`no`}</td>
        <td>${e.restart_count}</td>
        <td>
          ${Tt(e.state)}
          ${e.state.state===`terminated`&&e.state.exit_code!=null?b` (exit ${e.state.exit_code})`:S}
          ${t?b`<div class="detail-message">${t}</div>`:S}
        </td>
        <td>
          ${Tt(n)}
          ${n.exit_code==null?S:b` (exit ${n.exit_code})`}
          ${n.finished_at?b`<div class="detail-message">
                  ${N(n.finished_at)} ago
                </div>`:S}
        </td>
      </tr>
    `}_renderDetailDialog(){let e=this._detailTarget,t=this._detail,n=t?.pod,r=this._closeDetail;return b`
      <div
        class="confirm-overlay"
        tabindex="-1"
        ${this._autofocusOverlay()}
        @click=${r}
        @keydown=${this._onOverlayKeydown(r)}
      >
        <div
          class="confirm-dialog detail-dialog"
          @click=${e=>e.stopPropagation()}
        >
          <h3>
            Pod
            <span class="confirm-ref">${e.namespace}/${e.pod_name}</span>
          </h3>
          ${this._detailError?b`<div class="inline-error">${this._detailError}</div>`:S}
          ${this._detailLoading?b`<ha-spinner></ha-spinner>`:S}
          ${t&&n?b`
                  <div class="detail-section">
                    <h4>Summary</h4>
                    <dl class="detail-summary">
                      <dt>Status</dt>
                      <dd>
                        ${q(e.pod)}${n.reason?b` (${n.reason})`:S}
                      </dd>
                      ${n.message?b`<dt>Message</dt>
                              <dd>${n.message}</dd>`:S}
                      <dt>Node</dt>
                      <dd>${n.node_name??`-`}</dd>
                      <dt>IP</dt>
                      <dd>${n.pod_ip??`-`}</dd>
                      <dt>Owner</dt>
                      <dd>
                        ${n.owner_kind?`${n.owner_kind}/${n.owner_name}`:`-`}
                      </dd>
                      <dt>QoS</dt>
                      <dd>${n.qos_class??`-`}</dd>
                      <dt>Age</dt>
                      <dd>${N(n.creation_timestamp)}</dd>
                      ${n.conditions.length?b`<dt>Conditions</dt>
                              <dd>${xt(n.conditions)}</dd>`:S}
                    </dl>
                  </div>
                  <div class="detail-section">
                    <h4>Containers</h4>
                    <table class="detail-table containers-table">
                      <thead>
                        <tr>
                          <th>Name</th>
                          <th>Image</th>
                          <th>Ready</th>
                          <th>Restarts</th>
                          <th>State</th>
                          <th>Last state</th>
                        </tr>
                      </thead>
                      <tbody>
                        ${n.containers.map(e=>this._renderContainerRow(e))}
                      </tbody>
                    </table>
                  </div>
                  <div class="detail-section">
                    <h4>Events</h4>
                    ${St(t,`pod`)}
                  </div>
                `:S}
          <div class="confirm-actions">
            ${M(this.hass)&&e.logsEnabled?b`<button
                    class="detail-logs"
                    @click=${()=>this._openLogsFromDetail(e)}
                  >
                    Logs
                  </button>`:S}
            <button @click=${r}>Close</button>
          </div>
        </div>
      </div>
    `}_renderLogsDialog(){let e=this._logsTarget,t=this._logsResult,n=this._logsWrap?`logs-output wrap`:`logs-output`,r=this._logsQuery.toLowerCase(),i=r&&t?.logs?t.logs.replace(/\n$/,``).split(`
`):[],a=i.filter(e=>e.toLowerCase().includes(r)),o=r?a.join(`
`)||`(no matching lines)`:t?.logs||`(no output)`;return b`
      <div
        class="confirm-overlay"
        tabindex="-1"
        ${this._autofocusOverlay()}
        @click=${this._closeLogs}
        @keydown=${this._onOverlayKeydown(this._closeLogs)}
      >
        <div
          class="confirm-dialog logs-dialog"
          @click=${e=>e.stopPropagation()}
        >
          <h3>
            Logs
            <span class="confirm-ref">${e.namespace}/${e.pod_name}</span>
          </h3>
          <div class="logs-controls">
            <input
              class="search-input logs-search"
              type="text"
              placeholder="Search logs..."
              .value=${this._logsQuery}
              @input=${e=>{this._logsQuery=e.target.value}}
            />
            ${r?b`<span class="logs-match-count"
                    >${a.length} of ${i.length} lines</span
                  >`:S}
            ${e.containers.length>1?b`
                    <select
                      class="filter-select"
                      title="Container"
                      .value=${this._logsContainer}
                      @change=${e=>this._setLogsOption(()=>{this._logsContainer=e.target.value})}
                    >
                      ${e.containers.map(e=>b`<option
                            value=${e}
                            ?selected=${e===this._logsContainer}
                          >
                            ${e}
                          </option>`)}
                    </select>
                  `:S}
            ${Et.map(e=>b`
                <button
                  class="filter-chip"
                  ?active=${this._logsTail===e}
                  @click=${()=>this._setLogsOption(()=>{this._logsTail=e})}
                >
                  ${e} lines
                </button>
              `)}
            <label class="logs-previous">
              <input
                type="checkbox"
                .checked=${this._logsPrevious}
                @change=${e=>this._setLogsOption(()=>{this._logsPrevious=e.target.checked,this._logsPrevious&&this._setLogsAuto(!1)})}
              />
              Previous container
            </label>
            <label class="logs-opt">
              <input
                type="checkbox"
                class="logs-wrap-toggle"
                .checked=${this._logsWrap}
                @change=${e=>{this._logsWrap=e.target.checked,Ft(this._logsWrap)}}
              />
              Wrap lines
            </label>
            <label class="logs-opt">
              <input
                type="checkbox"
                class="logs-auto-toggle"
                .checked=${this._logsAuto}
                ?disabled=${this._logsPrevious}
                @change=${e=>this._setLogsAuto(e.target.checked)}
              />
              Auto-refresh
            </label>
          </div>
          ${this._logsError?b`
                  <div class="inline-error">
                    ${this._logsError.message}
                    ${this._logsError.forbidden?b`<br />The integration's ServiceAccount needs
                            <code>get</code> on <code>pods/log</code> — see the
                            <a href=${bt} target="_blank" rel="noreferrer"
                              >RBAC docs</a
                            >.`:S}
                  </div>
                `:S}
          ${t?.truncated?b`<div class="logs-note">
                  Output truncated — showing the newest part only.
                </div>`:S}
          ${this._logsLoading&&!t?b`<ha-spinner></ha-spinner>`:t?b`<pre class=${n}>${o}</pre>`:S}
          <div class="confirm-actions">
            <button @click=${()=>this._fetchLogs()} ?disabled=${this._logsLoading}>
              ${this._logsLoading?`Loading...`:`Refresh`}
            </button>
            <button @click=${this._copyLogs} ?disabled=${!t}>
              ${this._logsCopied?`Copied`:`Copy`}
            </button>
            <button @click=${this._downloadLogs} ?disabled=${!t?.logs}>
              Download
            </button>
            <button @click=${this._closeLogs}>Close</button>
          </div>
        </div>
      </div>
    `}};z([k()],Y.prototype,`_searchQuery`,void 0),z([k()],Y.prototype,`_phaseFilter`,void 0),z([k()],Y.prototype,`_namespaceFilter`,void 0),z([k()],Y.prototype,`_sortField`,void 0),z([k()],Y.prototype,`_sortAsc`,void 0),z([k()],Y.prototype,`_deleteConfirm`,void 0),z([k()],Y.prototype,`_deleting`,void 0),z([k()],Y.prototype,`_visibleColumns`,void 0),z([k()],Y.prototype,`_columnMenuOpen`,void 0),z([k()],Y.prototype,`_actionError`,void 0),z([k()],Y.prototype,`_logsTarget`,void 0),z([k()],Y.prototype,`_logsContainer`,void 0),z([k()],Y.prototype,`_logsTail`,void 0),z([k()],Y.prototype,`_logsPrevious`,void 0),z([k()],Y.prototype,`_logsResult`,void 0),z([k()],Y.prototype,`_logsLoading`,void 0),z([k()],Y.prototype,`_logsError`,void 0),z([k()],Y.prototype,`_logsCopied`,void 0),z([k()],Y.prototype,`_logsWrap`,void 0),z([k()],Y.prototype,`_logsAuto`,void 0),z([k()],Y.prototype,`_logsQuery`,void 0),z([k()],Y.prototype,`_detailTarget`,void 0),z([k()],Y.prototype,`_detail`,void 0),z([k()],Y.prototype,`_detailLoading`,void 0),z([k()],Y.prototype,`_detailError`,void 0),Y=z([D(`k8s-pods-table`)],Y);var Bt=864e5;function Vt(e){let t=Date.now();return e.not_after&&Date.parse(e.not_after)<t?`Expired`:e.ready?e.renewal_time&&Date.parse(e.renewal_time)<t-Bt?`Renewal Overdue`:`Ready`:`Not Ready`}function Ht(e){let t=Date.parse(e)-Date.now(),n=Math.abs(t)/1e3,r=n<3600?`${Math.floor(n/60)}m`:n<86400?`${Math.floor(n/3600)}h`:`${Math.floor(n/86400)}d`;return t>=0?`in ${r}`:`${r} ago`}var Ut=[`Ingress`,`HTTPRoute`,`Certificate`,`LoadBalancer`,`NodePort`,`ClusterIP`,`ExternalName`],X=class extends B{constructor(...e){super(...e),this._services=null,this._httproutes=null,this._certificates=null,this._ingressError=null,this._servicesError=null,this._httprouteError=null,this._certificateError=null,this._searchQuery=``,this._typeFilter=`all`,this.tab=`network`,this.loadErrorFallback=`Failed to load network data`}readQuery(){this._searchQuery=L(`search`)??``,this._typeFilter=R(L(`type`),[`all`,`Services`,...Ut],`all`)}willUpdate(e){super.willUpdate(e),(e.has(`_typeFilter`)||e.has(`_searchQuery`))&&this._syncQuery({search:this._searchQuery,type:this._typeFilter===`all`?``:this._typeFilter})}clusterList(){let e=[...this._data?.clusters??[],...this._services?.clusters??[],...this._httproutes?.clusters??[],...this._certificates?.clusters??[]];return[...new Map(e.map(e=>[e.entry_id,e])).values()]}hasData(){return this._data!==null||this._services!==null||this._httproutes!==null||this._certificates!==null}async fetchData(){let[e,t,n,r]=await Promise.allSettled([this.hass.callWS({type:`kubernetes/ingresses/list`}),this.hass.callWS({type:`kubernetes/services/list`}),this.hass.callWS({type:`kubernetes/httproutes/list`}),this.hass.callWS({type:`kubernetes/certificates/list`})]);if(e.status===`fulfilled`?(this._data=e.value,this._ingressError=null):this._ingressError=P(e.reason,`Failed to load ingress data`),t.status===`fulfilled`?(this._services=t.value,this._servicesError=null):this._servicesError=P(t.reason,`Failed to load service data`),n.status===`fulfilled`?(this._httproutes=n.value,this._httprouteError=null):this._httprouteError=P(n.reason,`Failed to load HTTPRoute data`),r.status===`fulfilled`?(this._certificates=r.value,this._certificateError=null):this._certificateError=P(r.reason,`Failed to load certificate data`),e.status===`rejected`&&this._servicesError&&this._httprouteError&&this._certificateError)throw e.reason}_getFilteredIngresses(e){if(!this._searchQuery)return e;let t=this._searchQuery.toLowerCase();return e.filter(e=>e.name.toLowerCase().includes(t)||e.namespace.toLowerCase().includes(t)||e.rules.some(e=>(e.host||``).toLowerCase().includes(t)))}_getFilteredServices(e){let t=e;if(this._typeFilter!==`all`&&this._typeFilter!==`Services`&&this._typeFilter!==`Ingress`&&this._typeFilter!==`HTTPRoute`&&this._typeFilter!==`Certificate`&&(t=t.filter(e=>e.type===this._typeFilter)),this._searchQuery){let e=this._searchQuery.toLowerCase();t=t.filter(t=>t.name.toLowerCase().includes(e)||t.namespace.toLowerCase().includes(e)||t.external_ips.some(t=>t.toLowerCase().includes(e)))}return t}_getFilteredHTTPRoutes(e){if(!this._searchQuery)return e;let t=this._searchQuery.toLowerCase();return e.filter(e=>e.name.toLowerCase().includes(t)||e.namespace.toLowerCase().includes(t)||e.hostnames.some(e=>e.toLowerCase().includes(t)))}_getFilteredCertificates(e){if(!this._searchQuery)return e;let t=this._searchQuery.toLowerCase();return e.filter(e=>e.name.toLowerCase().includes(t)||e.namespace.toLowerCase().includes(t)||e.dns_names.some(e=>e.toLowerCase().includes(t)))}_gatewaysOf(e){return[...new Set(e.parent_refs.map(e=>e.name))].filter(Boolean).join(`, `)||`—`}_backendsOf(e){let t=e.rules.flatMap(e=>e.backend_refs.map(e=>e.name));return[...new Set(t)].filter(Boolean).join(`, `)||`—`}_services_of(e){return[...new Set(e.rules.map(e=>e.service_name))].filter(Boolean).join(`, `)}_hasTls(e){return e.tls_hosts.length>0||e.urls.some(e=>e.startsWith(`https://`))}_formatPort(e){let t=e.target_port!=null&&String(e.target_port)!==String(e.port)?`→${e.target_port}`:``,n=e.node_port?` (node ${e.node_port})`:``;return`${e.port}${t}/${e.protocol}${n}`}static{this.styles=[V,U,W,G,H,o`
      /* stateStyles' .empty is 64px padding; network uses .empty for five
       in-section messages, where that much padding doubles up. */
      .empty {
        padding: 32px 16px;
      }

      .inline-error {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 10px 16px;
        margin-bottom: 16px;
        border-radius: 8px;
        background: rgba(var(--rgb-error-color, 244, 67, 54), 0.1);
        color: var(--error-color, #f44336);
        font-size: 14px;
        --mdc-icon-size: 18px;
      }

      .section-title {
        font-size: 18px;
        font-weight: 500;
        color: var(--primary-text-color);
        margin: 24px 0 12px;
      }

      .section-title:first-of-type {
        margin-top: 0;
      }

      .network-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 13px;
      }

      .network-table th {
        text-align: left;
        padding: 10px 12px;
        color: var(--secondary-text-color);
        font-weight: 500;
        border-bottom: 2px solid var(--divider-color);
        white-space: nowrap;
      }

      .network-table td {
        padding: 8px 12px;
        border-bottom: 1px solid var(--divider-color);
        vertical-align: middle;
      }

      .network-table tr:last-child td {
        border-bottom: none;
      }

      .network-table tr:hover td {
        background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.04);
      }

      .mono {
        font-family: monospace;
        white-space: nowrap;
      }

      .url-link {
        display: block;
        color: var(--primary-color);
        text-decoration: none;
        white-space: nowrap;
      }

      .url-link:hover {
        text-decoration: underline;
      }

      .badge-type-nodeport {
        background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.15);
        color: var(--primary-color);
      }

      .secondary {
        color: var(--secondary-text-color);
        font-size: 12px;
        white-space: nowrap;
      }

      .badge-type-clusterip {
        background: rgba(var(--rgb-secondary-text-color, 114, 114, 114), 0.15);
        color: var(--secondary-text-color);
      }
    `]}render(){let e=this.renderState(!1);if(e!==S)return e;let t=this._data?.clusters??[],n=this._services?.clusters??[],r=this._httproutes?.clusters??[],i=t.some(e=>e.ingresses.length>0),a=n.some(e=>e.services.length>0),o=r.some(e=>e.httproutes.length>0),s=this._certificates?.clusters??[],c=s.some(e=>e.certificates.length>0);return!this._ingressError&&!this._servicesError&&!this._httprouteError&&!this._certificateError&&!i&&!a&&!o&&!c?b`<div class="empty">
        No ingresses, HTTPRoutes, certificates, or services found.
      </div>`:b`
      ${this.renderStaleHint()}
      <div class="filters">
        ${this.renderClusterFilter()}
        <input
          class="search-input"
          type="text"
          placeholder="Search ingresses, HTTPRoutes, certificates, and services…"
          .value=${this._searchQuery}
          @input=${e=>this._searchQuery=e.target.value}
        />
        <select
          class="filter-select"
          .value=${this._typeFilter}
          @change=${e=>{this._typeFilter=e.target.value}}
        >
          <option value="all">All types</option>
          <option value="Services">Services</option>
          ${Ut.map(e=>b`<option value=${e} ?selected=${e===this._typeFilter}>${e}</option>`)}
        </select>
      </div>

      ${this._typeFilter===`all`||this._typeFilter===`Ingress`?b`
              <h2 class="section-title">Ingresses</h2>
              ${this._ingressError?this._renderInlineError(this._ingressError):i?this.shownClusters(t).map(e=>this._renderCluster(e)):b`<div class="empty">No ingresses found.</div>`}
            `:S}
      ${this._typeFilter===`HTTPRoute`||this._typeFilter===`all`&&(o||this._httprouteError)?b`
              <h2 class="section-title">HTTPRoutes</h2>
              ${this._httprouteError?this._renderInlineError(this._httprouteError):o?this.shownClusters(r).map(e=>this._renderHTTPRouteCluster(e)):b`<div class="empty">No HTTPRoutes found.</div>`}
            `:S}
      ${this._typeFilter===`Certificate`||this._typeFilter===`all`&&(c||this._certificateError)?b`
              <h2 class="section-title">Certificates</h2>
              ${this._certificateError?this._renderInlineError(this._certificateError):c?this.shownClusters(s).map(e=>this._renderCertificateCluster(e)):b`<div class="empty">No certificates found.</div>`}
            `:S}
      ${this._typeFilter!==`Ingress`&&this._typeFilter!==`HTTPRoute`&&this._typeFilter!==`Certificate`?b`
              <h2 class="section-title">Services</h2>
              ${this._servicesError?this._renderInlineError(this._servicesError):a?this.shownClusters(n).map(e=>this._renderServiceCluster(e)):b`<div class="empty">No services found.</div>`}
            `:S}
    `}_renderInlineError(e){return b`
      <div class="inline-error">
        <ha-icon icon="mdi:alert-circle"></ha-icon>
        <span>${e}</span>
      </div>
    `}_renderCluster(e){if(!e.ingresses.length)return S;let t=this._getFilteredIngresses(e.ingresses);return b`
      <div class="cluster-section">
        ${this._data.clusters.length>1?b`<div class="cluster-name">${e.cluster_name}</div>`:S}
        ${t.length===0?b`<div class="empty">No ingresses match your search.</div>`:this._renderTable(t)}
      </div>
    `}_renderTable(e){return b`
      <ha-card>
        <div class="table-wrapper">
          <table class="network-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Namespace</th>
                <th>Class</th>
                <th>URLs</th>
                <th>Service</th>
                <th>TLS</th>
                <th>Age</th>
              </tr>
            </thead>
            <tbody>
              ${e.map(e=>b`
                  <tr>
                    <td>${e.name}</td>
                    <td>${e.namespace}</td>
                    <td>${e.ingress_class||`—`}</td>
                    <td>${this._renderUrls(e.urls)}</td>
                    <td>${this._services_of(e)||`—`}</td>
                    <td>${this._renderTlsBadge(e)}</td>
                    <td>${N(e.creation_timestamp)}</td>
                  </tr>
                `)}
            </tbody>
          </table>
        </div>
      </ha-card>
    `}_renderHTTPRouteCluster(e){if(!e.httproutes.length)return S;let t=this._getFilteredHTTPRoutes(e.httproutes);return b`
      <div class="cluster-section">
        ${this._httproutes.clusters.length>1?b`<div class="cluster-name">${e.cluster_name}</div>`:S}
        ${t.length===0?b`<div class="empty">No HTTPRoutes match your search.</div>`:this._renderHTTPRoutesTable(t)}
      </div>
    `}_renderHTTPRoutesTable(e){return b`
      <ha-card>
        <div class="table-wrapper">
          <table class="network-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Namespace</th>
                <th>URLs</th>
                <th>Gateway</th>
                <th>Backend</th>
                <th>Status</th>
                <th>Age</th>
              </tr>
            </thead>
            <tbody>
              ${e.map(e=>b`
                  <tr>
                    <td>${e.name}</td>
                    <td>${e.namespace}</td>
                    <td>${this._renderUrls(e.urls)}</td>
                    <td>${this._gatewaysOf(e)}</td>
                    <td>${this._backendsOf(e)}</td>
                    <td>${this._renderHTTPRouteStatusBadge(e)}</td>
                    <td>${N(e.creation_timestamp)}</td>
                  </tr>
                `)}
            </tbody>
          </table>
        </div>
      </ha-card>
    `}_renderHTTPRouteStatusBadge(e){return e.accepted&&e.resolved_refs?b`<span class="badge badge-ready">Accepted</span>`:b`<span class="badge badge-pending">Not Ready</span>`}_renderCertificateCluster(e){if(!e.certificates.length)return S;let t=this._getFilteredCertificates(e.certificates);return b`
      <div class="cluster-section">
        ${this._certificates.clusters.length>1?b`<div class="cluster-name">${e.cluster_name}</div>`:S}
        ${t.length===0?b`<div class="empty">No certificates match your search.</div>`:this._renderCertificatesTable(t)}
      </div>
    `}_renderCertificatesTable(e){return b`
      <ha-card>
        <div class="table-wrapper">
          <table class="network-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Namespace</th>
                <th>DNS Names</th>
                <th>Issuer</th>
                <th>Expires</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              ${e.map(e=>b`
                  <tr>
                    <td>${e.name}</td>
                    <td>${e.namespace}</td>
                    <td>
                      ${e.dns_names.length?e.dns_names.map(e=>b`<div>${e}</div>`):`—`}
                    </td>
                    <td>${e.issuer_kind}/${e.issuer_name||`—`}</td>
                    <td>
                      ${e.not_after?b`<div>${Ht(e.not_after)}</div>
                              <div class="secondary">
                                ${new Date(e.not_after).toLocaleString()}
                              </div>`:`—`}
                    </td>
                    <td>${this._renderCertificateStatusBadge(e)}</td>
                  </tr>
                `)}
            </tbody>
          </table>
        </div>
      </ha-card>
    `}_renderCertificateStatusBadge(e){let t=Vt(e);return t===`Ready`?b`<span class="badge badge-ready">Ready</span>`:b`<span class="badge badge-failed" title=${e.message??``}
          >${t}</span
        >`}_renderServiceCluster(e){if(!e.services.length)return S;let t=this._getFilteredServices(e.services);return b`
      <div class="cluster-section">
        ${this._services.clusters.length>1?b`<div class="cluster-name">${e.cluster_name}</div>`:S}
        ${t.length===0?b`<div class="empty">No services match your filters.</div>`:this._renderServicesTable(t)}
      </div>
    `}_renderServicesTable(e){return b`
      <ha-card>
        <div class="table-wrapper">
          <table class="network-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Namespace</th>
                <th>Type</th>
                <th>Cluster IP</th>
                <th>External</th>
                <th>Ports</th>
                <th>Age</th>
              </tr>
            </thead>
            <tbody>
              ${e.map(e=>b`
                  <tr>
                    <td>${e.name}</td>
                    <td>${e.namespace}</td>
                    <td>
                      <span class="badge badge-type-${e.type.toLowerCase()}"
                        >${e.type}</span
                      >
                    </td>
                    <td class="mono">${e.cluster_ip||`—`}</td>
                    <td>${this._renderExternal(e)}</td>
                    <td class="mono">
                      ${e.ports.length?e.ports.map(e=>b`<div>${this._formatPort(e)}</div>`):`—`}
                    </td>
                    <td>${N(e.creation_timestamp)}</td>
                  </tr>
                `)}
            </tbody>
          </table>
        </div>
      </ha-card>
    `}_renderExternal(e){return e.urls.length?this._renderUrls(e.urls):e.external_ips.length?e.external_ips.map(e=>b`<div class="mono">${e}</div>`):`—`}_renderUrls(e){return e.length?e.map(e=>b`
        <a class="url-link" href=${e} target="_blank" rel="noopener noreferrer"
          >${e}</a
        >
      `):`—`}_renderTlsBadge(e){return this._hasTls(e)?b`<span class="badge badge-tls">TLS</span>`:b`<span class="badge badge-plain">HTTP</span>`}};z([k()],X.prototype,`_services`,void 0),z([k()],X.prototype,`_httproutes`,void 0),z([k()],X.prototype,`_certificates`,void 0),z([k()],X.prototype,`_ingressError`,void 0),z([k()],X.prototype,`_servicesError`,void 0),z([k()],X.prototype,`_httprouteError`,void 0),z([k()],X.prototype,`_certificateError`,void 0),z([k()],X.prototype,`_searchQuery`,void 0),z([k()],X.prototype,`_typeFilter`,void 0),X=z([D(`k8s-network`)],X);var Wt=[`all`,`Bound`,`Pending`,`Lost`,`problems`],Gt={ReadWriteOnce:`RWO`,ReadOnlyMany:`ROX`,ReadWriteMany:`RWX`,ReadWriteOncePod:`RWOP`},Z=class extends B{constructor(...e){super(...e),this._searchQuery=``,this._namespaceFilter=`all`,this._statusFilter=`all`,this.tab=`storage`,this.loadErrorFallback=`Failed to load storage`}readQuery(){this._searchQuery=L(`search`)??``,this._namespaceFilter=L(`namespace`)||`all`,this._statusFilter=R(L(`status`),Wt,`all`)}willUpdate(e){if(super.willUpdate(e),this._data&&this._namespaceFilter!==`all`){let e=this._namespaces();e.length&&!e.includes(this._namespaceFilter)&&(this._namespaceFilter=`all`)}(e.has(`_searchQuery`)||e.has(`_namespaceFilter`)||e.has(`_statusFilter`))&&this._syncQuery({search:this._searchQuery,namespace:this._namespaceFilter===`all`?``:this._namespaceFilter,status:this._statusFilter===`all`?``:this._statusFilter})}async fetchData(){this._data=await this.hass.callWS({type:`kubernetes/storage/list`})}_namespaces(){let e=this.shownClusters(this._data.clusters).flatMap(e=>e.pvcs.map(e=>e.namespace));return[...new Set(e)].sort()}_filtered(e){let t=this._searchQuery.toLowerCase(),n=this._statusFilter;return e.filter(e=>(this._namespaceFilter===`all`||e.namespace===this._namespaceFilter)&&(n===`all`||(n===`problems`?!!e.problem:e.phase===n))&&(!t||[e.namespace,e.name,e.storage_class,e.volume_name].some(e=>(e??``).toLowerCase().includes(t))))}_renderPvcs(e){let t=this._filtered(e.pvcs);return t.length?b`<ha-card>
      <div class="table-wrapper">
        <table class="detail-table pvc-table">
          <thead>
            <tr>
              <th>Namespace</th>
              <th>Name</th>
              <th>Status</th>
              <th>Capacity</th>
              <th>Storage class</th>
              <th>Access</th>
              <th>Volume</th>
              <th>Age</th>
            </tr>
          </thead>
          <tbody>
            ${t.map(e=>b`
                <tr>
                  <td>${e.namespace}</td>
                  <td>${e.name}</td>
                  <td>
                    <span
                      class="badge ${e.problem?`badge-failed`:e.phase===`Bound`?`badge-healthy`:`badge-pending`}"
                      title=${e.problem===`Pending`?`Pending for more than 15 minutes`:S}
                      >${e.phase}</span
                    >
                  </td>
                  <td>${e.capacity??e.requested??`-`}</td>
                  <td>${e.storage_class??`(default)`}</td>
                  <td>
                    ${e.access_modes.map(e=>Gt[e]??e).join(`, `)||`-`}
                  </td>
                  <td class="volume">${e.volume_name??`-`}</td>
                  <td>
                    ${e.creation_timestamp?N(e.creation_timestamp):`-`}
                  </td>
                </tr>
              `)}
          </tbody>
        </table>
      </div>
    </ha-card>`:b`<div class="detail-note">
        ${e.pvcs.length?`No PersistentVolumeClaims match the filters.`:`No PersistentVolumeClaims.`}
      </div>`}_renderClasses(e){return e.storageclasses.length?b`<h3 class="section-title">StorageClasses</h3>
      <ha-card>
        <div class="table-wrapper">
          <table class="detail-table sc-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Provisioner</th>
                <th>Binding mode</th>
                <th>Reclaim policy</th>
                <th>Expansion</th>
              </tr>
            </thead>
            <tbody>
              ${e.storageclasses.map(e=>b`
                  <tr>
                    <td>
                      ${e.name}
                      ${e.is_default?b`<span class="badge badge-plain">default</span>`:S}
                    </td>
                    <td>${e.provisioner}</td>
                    <td>${e.volume_binding_mode}</td>
                    <td>${e.reclaim_policy}</td>
                    <td>${e.allow_volume_expansion?`Yes`:`No`}</td>
                  </tr>
                `)}
            </tbody>
          </table>
        </div>
      </ha-card>`:S}static{this.styles=[V,U,W,G,H,Ct,o`
      .pvc-table td,
      .sc-table td {
        padding: 8px 12px;
      }

      .volume {
        font-family: var(--code-font-family, monospace);
        font-size: 12px;
      }

      .section-title {
        margin: 16px 0 8px;
        font-size: 16px;
        font-weight: 500;
      }
    `]}render(){let e=this.renderState(!this._data?.clusters.length);if(e!==S)return e;let t=this._data.clusters;return b`
      ${this.renderStaleHint()}
      <div class="filters">
        ${this.renderClusterFilter()}
        <input
          class="search-input"
          type="text"
          placeholder="Search PVCs…"
          .value=${this._searchQuery}
          @input=${e=>this._searchQuery=e.target.value}
        />
        <select
          class="filter-select"
          .value=${this._namespaceFilter}
          @change=${e=>{this._namespaceFilter=e.target.value}}
        >
          <option value="all">All namespaces</option>
          ${this._namespaces().map(e=>b`<option value=${e} ?selected=${e===this._namespaceFilter}>
                ${e}
              </option>`)}
        </select>
        ${Wt.map(e=>b`
            <button
              class="filter-chip"
              ?active=${this._statusFilter===e}
              @click=${()=>{this._statusFilter=e}}
            >
              ${e===`all`?`All`:e===`problems`?`Problems`:e}
            </button>
          `)}
      </div>
      ${this.shownClusters(t).map(e=>b`<div class="cluster-section">
            ${t.length>1?b`<div class="cluster-name">${e.cluster_name}</div>`:S}
            ${this._renderPvcs(e)} ${this._renderClasses(e)}
          </div>`)}
    `}};z([k()],Z.prototype,`_searchQuery`,void 0),z([k()],Z.prototype,`_namespaceFilter`,void 0),z([k()],Z.prototype,`_statusFilter`,void 0),Z=z([D(`k8s-storage`)],Z);var Kt={Pod:`/pods`,Deployment:`/workloads`,StatefulSet:`/workloads`,DaemonSet:`/workloads`,CronJob:`/workloads`,Job:`/workloads`,Node:`/nodes`},qt=class extends B{constructor(...e){super(...e),this._searchQuery=``,this._namespaceFilter=`all`,this.tab=`events`,this.subscribe=!1,this.loadErrorFallback=`Failed to load events`}readQuery(){this._searchQuery=L(`search`)??``,this._namespaceFilter=L(`namespace`)||`all`}willUpdate(e){if(super.willUpdate(e),this._data&&this._namespaceFilter!==`all`){let e=this._namespaces();e.length&&!e.includes(this._namespaceFilter)&&(this._namespaceFilter=`all`)}(e.has(`_searchQuery`)||e.has(`_namespaceFilter`))&&this._syncQuery({search:this._searchQuery,namespace:this._namespaceFilter===`all`?``:this._namespaceFilter})}async fetchData(){this._data=await this.hass.callWS({type:`kubernetes/events/list`})}_namespaces(){let e=this.shownClusters(this._data.clusters).flatMap(e=>e.events.map(e=>e.namespace));return[...new Set(e.filter(e=>!!e))].sort()}_filtered(e){let t=this._searchQuery.toLowerCase();return e.filter(e=>(this._namespaceFilter===`all`||e.namespace===this._namespaceFilter)&&(!t||[e.namespace,e.kind,e.name,e.reason,e.message].some(e=>(e??``).toLowerCase().includes(t))))}_renderObject(e,t){let n=`${t.kind??`?`}/${t.name??`?`}`,r=t.kind?Kt[t.kind]:void 0;if(!r||!t.name)return n;let i=()=>F(`${this.prefix}${this.clusterTarget(I(r,t.name),e)}`);return b`<span
      class="object-link"
      role="button"
      tabindex="0"
      @click=${i}
      @keydown=${e=>{(e.key===`Enter`||e.key===` `)&&(e.preventDefault(),i())}}
      >${n}</span
    >`}_renderCluster(e,t){let n=this._filtered(e.events),r;return r=e.events_error===`forbidden`?b`<div class="inline-error events-forbidden">
        The integration's ServiceAccount needs <code>list</code> on
        <code>events</code> — see the
        <a href=${bt} target="_blank" rel="noreferrer">RBAC docs</a>.
      </div>`:e.events_error?b`<div class="inline-error">Failed to load events.</div>`:n.length?b`<ha-card>
        <div class="table-wrapper">
          <table class="detail-table events-table">
            <thead>
              <tr>
                <th>Namespace</th>
                <th>Object</th>
                <th>Reason</th>
                <th>Age</th>
                <th>Count</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>
              ${n.map(t=>b`
                  <tr>
                    <td>${t.namespace??`-`}</td>
                    <td>${this._renderObject(e.entry_id,t)}</td>
                    <td class="event-warning">${t.reason??`-`}</td>
                    <td>${t.timestamp?N(t.timestamp):`-`}</td>
                    <td>${t.count}</td>
                    <td class="detail-message">${t.message??``}</td>
                  </tr>
                `)}
            </tbody>
          </table>
        </div>
      </ha-card>`:b`<div class="detail-note">
        ${e.events.length?`No warning events match the filters.`:`No warning events.`}
      </div>`,b`<div class="cluster-section">
      ${t?b`<div class="cluster-name">${e.cluster_name}</div>`:S}
      ${r}
    </div>`}static{this.styles=[V,U,G,H,Ct,o`
      .events-table td {
        padding: 8px 12px;
      }

      .object-link {
        cursor: pointer;
        color: var(--primary-color);
      }

      .object-link:hover,
      .object-link:focus-visible {
        text-decoration: underline;
      }
    `]}render(){let e=this.renderState(!this._data?.clusters.length);if(e!==S)return e;let t=this._data.clusters;return b`
      ${this.renderStaleHint()}
      <div class="filters">
        ${this.renderClusterFilter()}
        <input
          class="search-input"
          type="text"
          placeholder="Search events…"
          .value=${this._searchQuery}
          @input=${e=>this._searchQuery=e.target.value}
        />
        <select
          class="filter-select"
          .value=${this._namespaceFilter}
          @change=${e=>{this._namespaceFilter=e.target.value}}
        >
          <option value="all">All namespaces</option>
          ${this._namespaces().map(e=>b`<option value=${e} ?selected=${e===this._namespaceFilter}>
                ${e}
              </option>`)}
        </select>
      </div>
      ${this.shownClusters(t).map(e=>this._renderCluster(e,t.length>1))}
    `}};z([k()],qt.prototype,`_searchQuery`,void 0),z([k()],qt.prototype,`_namespaceFilter`,void 0),qt=z([D(`k8s-events`)],qt);var Jt={Complete:`complete`,Failed:`failed`,Retrying:`degraded`,Running:`running`,Suspended:`suspended`,Pending:`pending`},Yt={healthy:{badgeClass:`badge-healthy`,label:`Healthy`},degraded:{badgeClass:`badge-degraded`,label:`Degraded`},stopped:{badgeClass:`badge-stopped`,label:`Stopped`}},Xt={deployment:{category:`deployments`,icon:`mdi:rocket-launch`,label:`Deployments`,emptyLabel:`deployments`,readyField:`available_replicas`,actionPrefix:`deploy_`,workloadType:`Deployment`},statefulset:{category:`statefulsets`,icon:`mdi:database`,label:`StatefulSets`,emptyLabel:`statefulsets`,readyField:`ready_replicas`,actionPrefix:`sts_`,workloadType:`StatefulSet`}},Zt=[`all`,`deployments`,`statefulsets`,`daemonsets`,`cronjobs`,`jobs`],Qt=[`all`,`healthy`,`degraded`,`stopped`],Q=class extends B{constructor(...e){super(...e),this._namespaceFilter=`all`,this._categoryFilter=`all`,this._statusFilter=`all`,this._searchQuery=``,this.tab=`workloads`,this._actionInProgress=/* @__PURE__ */ new Set,this._actionError=null,this._jobDeleteConfirm=null,this._deletingJob=!1,this._collapsedCategories=/* @__PURE__ */ new Set,this._scaleTarget=null,this._scaleValue=0,this._scaling=!1,this._detailTarget=null,this._detail=null,this._detailLoading=!1,this._detailError=null,this._detailRequest=0,this.loadErrorFallback=`Failed to load workloads data`}readQuery(){this._namespaceFilter=L(`namespace`)||`all`,this._categoryFilter=R(L(`category`),Zt,`all`),this._statusFilter=R(L(`status`),Qt,`all`),this._searchQuery=L(`search`)??``}willUpdate(e){if(super.willUpdate(e),this._data&&this._namespaceFilter!==`all`){let e=this.shownClusters(this._data.clusters).flatMap(e=>this._getNamespaces(e));e.length&&!e.includes(this._namespaceFilter)&&(this._namespaceFilter=`all`)}(e.has(`_namespaceFilter`)||e.has(`_categoryFilter`)||e.has(`_statusFilter`)||e.has(`_searchQuery`))&&this._syncQuery({search:this._searchQuery,namespace:this._namespaceFilter===`all`?``:this._namespaceFilter,category:this._categoryFilter===`all`?``:this._categoryFilter,status:this._statusFilter===`all`?``:this._statusFilter})}async fetchData(){let e=await this.hass.callWS({type:`kubernetes/workloads/list`});this._data=e}_getNamespaces(e){let t=/* @__PURE__ */ new Set;for(let n of e.deployments)t.add(n.namespace);for(let n of e.statefulsets)t.add(n.namespace);for(let n of e.daemonsets)t.add(n.namespace);for(let n of e.cronjobs)t.add(n.namespace);for(let n of e.jobs)t.add(n.namespace);return[...t].sort()}_toggleCategory(e){this._collapsedCategories=rt(this._collapsedCategories,e)}_handleCategoryKeydown(e,t){(e.key===`Enter`||e.key===` `)&&(e.preventDefault(),this._toggleCategory(t))}_matchesNamespace(e){return this._namespaceFilter===`all`||e===this._namespaceFilter}_matchesSearch(e){return!this._searchQuery||e.toLowerCase().includes(this._searchQuery.toLowerCase())}_formatAgo(e){let t=N(e);return t===`N/A`?t:`${t} ago`}async _runAction(e,t){let n=new Set(this._actionInProgress);n.add(e),this._actionInProgress=n;try{await t()}catch(e){let t=P(e,`Action failed`);this._actionError=`Action failed: ${t}`,console.error(`[k8s-workloads] Action failed:`,e)}finally{let t=new Set(this._actionInProgress);t.delete(e),this._actionInProgress=t}}_callService(e,t,n){return this._runAction(n,async()=>{await this.hass.callService(`kubernetes`,e,t),this._scheduleReload(2e3)})}_setCronJobSuspend(e,t,n,r){return this._runAction(r,async()=>{await this.hass.callWS({type:`kubernetes/cronjobs/suspend`,entry_id:e,cronjob_name:t.name,namespace:t.namespace,suspend:n}),await this._loadData()})}static{this.styles=[gt,V,U,W,st,H,Ct,o`
      .category-section {
        margin-bottom: 20px;
      }

      .category-header {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 8px 0;
        font-size: 16px;
        font-weight: 500;
        color: var(--primary-text-color);
        --mdc-icon-size: 20px;
        cursor: pointer;
        user-select: none;
      }

      .category-header:hover {
        color: var(--primary-color);
      }

      .category-chevron {
        --mdc-icon-size: 18px;
        transition: transform 0.2s;
        margin-left: auto;
      }

      .category-chevron[data-collapsed] {
        transform: rotate(-90deg);
      }

      .category-count {
        font-size: 13px;
        color: var(--secondary-text-color);
        font-weight: 400;
      }

      .workload-card {
        margin-bottom: 8px;
        border-radius: 12px;
        overflow: hidden;
      }

      .workload-row {
        display: flex;
        align-items: center;
        gap: 16px;
        padding: 12px 16px;
        font-size: 14px;
      }

      .workload-info {
        flex: 1;
        min-width: 0;
      }

      .workload-name {
        font-weight: 500;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
      }

      .workload-link {
        cursor: pointer;
      }

      .workload-link:hover,
      .workload-link:focus-visible,
      .detail-pod-link:hover,
      .detail-pod-link:focus-visible {
        color: var(--primary-color);
        text-decoration: underline;
        outline: none;
      }

      .detail-pod-link {
        cursor: pointer;
      }

      .workload-namespace {
        font-size: 12px;
        color: var(--secondary-text-color);
      }

      .replica-info {
        font-size: 13px;
        color: var(--secondary-text-color);
        white-space: nowrap;
      }

      .replica-info.scalable {
        cursor: pointer;
        border-radius: 4px;
        padding: 2px 6px;
        transition: background 0.2s;
      }

      .replica-info.scalable:hover,
      .replica-info.scalable:focus {
        background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.1);
        color: var(--primary-color);
        outline: none;
      }

      .schedule-info {
        font-size: 13px;
        color: var(--secondary-text-color);
        font-family: monospace;
      }

      .workload-actions {
        display: flex;
        gap: 4px;
        flex-shrink: 0;
      }

      .last-schedule {
        font-size: 12px;
        color: var(--secondary-text-color);
      }

      .hpa-warning {
        color: var(--warning-color, #ff9800);
        font-size: 13px;
      }

      .scale-controls {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 12px;
        margin-bottom: 20px;
      }

      .scale-btn {
        display: flex;
        align-items: center;
        justify-content: center;
        width: 36px;
        height: 36px;
        border-radius: 50%;
        border: 1px solid var(--divider-color);
        background: transparent;
        color: var(--primary-text-color);
        cursor: pointer;
        --mdc-icon-size: 18px;
      }

      .scale-btn:hover:not(:disabled) {
        background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.1);
        border-color: var(--primary-color);
        color: var(--primary-color);
      }

      .scale-btn:disabled {
        opacity: 0.4;
        cursor: not-allowed;
      }

      .scale-input {
        width: 64px;
        text-align: center;
        font-size: 20px;
        font-weight: 500;
        padding: 6px;
        border: 1px solid var(--divider-color);
        border-radius: 8px;
        background: var(--card-background-color, var(--primary-background-color));
        color: var(--primary-text-color);
      }

      .scale-input:focus {
        outline: none;
        border-color: var(--primary-color);
      }

      .confirm-actions .scale-action {
        background: var(--primary-color);
        color: var(--text-primary-color, #fff);
        border-color: var(--primary-color);
      }

      .confirm-actions .scale-action:hover:not(:disabled) {
        opacity: 0.9;
      }

      .confirm-actions .scale-action:disabled {
        opacity: 0.6;
        cursor: not-allowed;
      }

      @media (max-width: 768px) {
        .workload-row {
          flex-wrap: wrap;
          gap: 8px;
        }

        /* .scalable stays: it is the only way to open the scale dialog. */
        .replica-info:not(.scalable),
        .schedule-info {
          display: none;
        }
      }
    `]}render(){let e=this.renderState(!this._data?.clusters.length);return e===S?b`
      ${this.renderStaleHint()}
      ${this._actionError?b`
              <div class="action-error">
                <span>${this._actionError}</span>
                <button
                  class="dismiss-btn"
                  @click=${()=>{this._actionError=null}}
                  title="Dismiss"
                >
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
            `:S}
      ${this._renderFilters()}
      ${this.shownClusters(this._data.clusters).map(e=>this._renderCluster(e))}
      ${this._jobDeleteConfirm?this._renderJobDeleteDialog():S}
      ${this._scaleTarget?this._renderScaleDialog():S}
      ${this._detailTarget?this._renderDetailDialog():S}
    `:e}_renderFilters(){let e=[...new Set(this.shownClusters(this._data.clusters).flatMap(e=>this._getNamespaces(e)))].sort();return b`
      <div class="filters">
        ${this.renderClusterFilter()}
        <input
          class="search-input"
          type="text"
          placeholder="Search workloads..."
          .value=${this._searchQuery}
          @input=${e=>{this._searchQuery=e.target.value}}
        />

        <select
          class="filter-select"
          .value=${this._namespaceFilter}
          @change=${e=>{this._namespaceFilter=e.target.value}}
        >
          <option value="all">All namespaces</option>
          ${e.map(e=>b`<option value=${e} ?selected=${e===this._namespaceFilter}>${e}</option>`)}
        </select>

        <select
          class="filter-select"
          .value=${this._categoryFilter}
          @change=${e=>{this._categoryFilter=e.target.value}}
        >
          <option value="all">All types</option>
          <option value="deployments">Deployments</option>
          <option value="statefulsets">StatefulSets</option>
          <option value="daemonsets">DaemonSets</option>
          <option value="cronjobs">CronJobs</option>
          <option value="jobs">Jobs</option>
        </select>

        ${Qt.map(e=>b`
            <button
              class="filter-chip"
              ?active=${this._statusFilter===e}
              @click=${()=>{this._statusFilter=e}}
            >
              ${e.charAt(0).toUpperCase()+e.slice(1)}
            </button>
          `)}
      </div>
    `}_renderCluster(e){let t=[this._shouldShowCategory(`deployments`)?this._renderReplicaCategory(`deployment`,e.deployments,e.entry_id,e.metrics_available):S,this._shouldShowCategory(`statefulsets`)?this._renderReplicaCategory(`statefulset`,e.statefulsets,e.entry_id,e.metrics_available):S,this._shouldShowCategory(`daemonsets`)?this._renderDaemonSets(e.daemonsets,e.entry_id,e.metrics_available):S,this._shouldShowCategory(`cronjobs`)?this._renderCronJobs(e.cronjobs,e.entry_id):S,this._shouldShowCategory(`jobs`)?this._renderJobs(e.entry_id,e.jobs):S],n=this._categoryFilter===`all`&&t.every(e=>e===S);return b`
      <div class="cluster-section">
        ${this._data.clusters.length>1?b`<div class="cluster-name">${e.cluster_name}</div>`:S}
        ${t}
        ${n?b`<div class="empty">No workloads match your filters.</div>`:S}
      </div>
    `}_shouldShowCategory(e){return this._categoryFilter===`all`||this._categoryFilter===e}_getReplicaStatus(e,t){return e.replicas===0?`stopped`:e.rollout_stalled||(e[Xt[t].readyField]||0)<e.replicas?`degraded`:`healthy`}_getDaemonSetStatus(e){return e.desired_number_scheduled===0?`stopped`:(e.number_available||0)<e.desired_number_scheduled?`degraded`:`healthy`}_matchesStatusFilter(e){return this._statusFilter===`all`||this._statusFilter===e}_renderReplicaCategory(e,t,n,r){let i=Xt[e],a=t.filter(t=>this._matchesNamespace(t.namespace)&&this._matchesSearch(t.name)&&this._matchesStatusFilter(this._getReplicaStatus(t,e)));return a.length===0&&this._categoryFilter!==`all`?b`<div class="empty">No ${i.emptyLabel} match your filters.</div>`:a.length===0?S:b`
      <div class="category-section">
        <div
          class="category-header"
          role="button"
          tabindex="0"
          @click=${()=>this._toggleCategory(i.category)}
          @keydown=${e=>this._handleCategoryKeydown(e,i.category)}
        >
          <ha-icon icon=${i.icon}></ha-icon>
          ${i.label}
          <span class="category-count">(${a.length})</span>
          <ha-icon
            class="category-chevron"
            icon="mdi:chevron-down"
            ?data-collapsed=${this._collapsedCategories.has(i.category)}
          ></ha-icon>
        </div>
        ${this._collapsedCategories.has(i.category)?S:a.map(t=>this._renderReplicaCard(e,t,n,r))}
      </div>
    `}_renderUsage(e,t){return e?b`<span class="replica-info usage">
      ${it(t.cpu_usage??0)} · ${at(t.memory_usage??0)}
    </span>`:S}_renderReplicaCard(e,t,n,r){let i=Xt[e],a=this._getReplicaStatus(t,e),o=`${i.actionPrefix}${t.namespace}_${t.name}`,s=this._actionInProgress.has(o),c=t[i.readyField]??0;return b`
      <ha-card class="workload-card">
        <div class="workload-row">
          <div class="workload-info">
            ${this._renderDetailLink(n,i.workloadType,t)}
            <div class="workload-namespace">${t.namespace}</div>
          </div>
          ${M(this.hass)?b`<span
                  class="replica-info scalable"
                  role="button"
                  tabindex="0"
                  title="Click to scale"
                  @click=${()=>this._openScaleDialog(n,t,i.workloadType)}
                  @keydown=${e=>{(e.key===`Enter`||e.key===` `)&&(e.preventDefault(),this._openScaleDialog(n,t,i.workloadType))}}
                >
                  ${c}/${t.replicas} ready
                </span>`:b`<span class="replica-info">
                  ${c}/${t.replicas} ready
                </span>`}
          ${this._renderUsage(r,t)}
          <span class="badge ${Yt[a].badgeClass}">
            ${Yt[a].label}
          </span>
          ${t.rollout_stalled?b`<span
                  class="badge badge-rollout-stalled"
                  title="Rollout stalled: ${t.rollout_reason??`unknown reason`}"
                  >Rollout stalled</span
                >`:S}
          ${t.hpa_managed?b`<span
                  class="badge badge-hpa"
                  title="Managed by HPA ${t.hpa_name} (${t.hpa_min_replicas}–${t.hpa_max_replicas} replicas)"
                  >HPA</span
                >`:S}
          <div class="workload-actions">
            ${M(this.hass)?b`
                    ${t.replicas===0?b`
                            <button
                              class="action-btn start"
                              title="Start (scale to 1)"
                              ?disabled=${s}
                              @click=${()=>this._callService(`start_workload`,{workload_name:t.name,namespace:t.namespace,workload_type:i.workloadType,entry_id:n},o)}
                            >
                              <ha-icon icon="mdi:play"></ha-icon>
                            </button>
                          `:b`
                            <button
                              class="action-btn stop"
                              title="Stop (scale to 0)"
                              ?disabled=${s}
                              @click=${()=>this._callService(`stop_workload`,{workload_name:t.name,namespace:t.namespace,workload_type:i.workloadType,entry_id:n},o)}
                            >
                              <ha-icon icon="mdi:stop"></ha-icon>
                            </button>
                          `}
                    <button
                      class="action-btn restart"
                      title="Rolling restart"
                      ?disabled=${s}
                      @click=${()=>this._callService(`restart_workload`,{workload_name:t.name,namespace:t.namespace,workload_type:i.workloadType,entry_id:n},o)}
                    >
                      <ha-icon icon="mdi:restart"></ha-icon>
                    </button>
                  `:S}
          </div>
        </div>
      </ha-card>
    `}_renderDaemonSets(e,t,n){let r=e.filter(e=>this._matchesNamespace(e.namespace)&&this._matchesSearch(e.name)&&this._matchesStatusFilter(this._getDaemonSetStatus(e)));return r.length===0&&this._categoryFilter!==`all`?b`<div class="empty">No daemonsets match your filters.</div>`:r.length===0?S:b`
      <div class="category-section">
        <div
          class="category-header"
          role="button"
          tabindex="0"
          @click=${()=>this._toggleCategory(`daemonsets`)}
          @keydown=${e=>this._handleCategoryKeydown(e,`daemonsets`)}
        >
          <ha-icon icon="mdi:lan"></ha-icon>
          DaemonSets
          <span class="category-count">(${r.length})</span>
          <ha-icon
            class="category-chevron"
            icon="mdi:chevron-down"
            ?data-collapsed=${this._collapsedCategories.has(`daemonsets`)}
          ></ha-icon>
        </div>
        ${this._collapsedCategories.has(`daemonsets`)?S:r.map(e=>this._renderDaemonSetCard(e,t,n))}
      </div>
    `}_renderDaemonSetCard(e,t,n){let r=this._getDaemonSetStatus(e),i=`ds_${e.namespace}_${e.name}`,a=this._actionInProgress.has(i);return b`
      <ha-card class="workload-card">
        <div class="workload-row">
          <div class="workload-info">
            ${this._renderDetailLink(t,`DaemonSet`,e)}
            <div class="workload-namespace">${e.namespace}</div>
          </div>
          <span class="replica-info">
            ${e.number_available??0}/${e.desired_number_scheduled} available
          </span>
          ${this._renderUsage(n,e)}
          <span class="badge ${Yt[r].badgeClass}">
            ${Yt[r].label}
          </span>
          <div class="workload-actions">
            ${M(this.hass)?b`
                    <button
                      class="action-btn restart"
                      title="Rolling restart"
                      ?disabled=${a}
                      @click=${()=>this._callService(`restart_workload`,{workload_name:e.name,namespace:e.namespace,workload_type:`DaemonSet`,entry_id:t},i)}
                    >
                      <ha-icon icon="mdi:restart"></ha-icon>
                    </button>
                  `:S}
          </div>
        </div>
      </ha-card>
    `}_renderCronJobs(e,t){let n=e.filter(e=>this._matchesNamespace(e.namespace)&&this._matchesSearch(e.name)),r=this._statusFilter===`all`?n:n.filter(e=>this._statusFilter===`stopped`?e.suspend:this._statusFilter===`healthy`&&!e.suspend);return r.length===0&&this._categoryFilter!==`all`?b`<div class="empty">No cronjobs match your filters.</div>`:r.length===0?S:b`
      <div class="category-section">
        <div
          class="category-header"
          role="button"
          tabindex="0"
          @click=${()=>this._toggleCategory(`cronjobs`)}
          @keydown=${e=>this._handleCategoryKeydown(e,`cronjobs`)}
        >
          <ha-icon icon="mdi:clock-outline"></ha-icon>
          CronJobs
          <span class="category-count">(${r.length})</span>
          <ha-icon
            class="category-chevron"
            icon="mdi:chevron-down"
            ?data-collapsed=${this._collapsedCategories.has(`cronjobs`)}
          ></ha-icon>
        </div>
        ${this._collapsedCategories.has(`cronjobs`)?S:r.map(e=>this._renderCronJobCard(e,t))}
      </div>
    `}_renderCronJobCard(e,t){let n=`cj_${e.namespace}_${e.name}`,r=this._actionInProgress.has(n);return b`
      <ha-card class="workload-card">
        <div class="workload-row">
          <div class="workload-info">
            <div class="workload-name">${e.name}</div>
            <div class="workload-namespace">${e.namespace}</div>
          </div>
          <span class="schedule-info">${e.schedule}</span>
          ${e.active_jobs_count>0?b`<span class="badge badge-active"
                  >${e.active_jobs_count} active</span
                >`:S}
          ${e.suspend?b`<span class="badge badge-suspended">Suspended</span>`:b`<span class="badge badge-healthy">Active</span>`}
          ${e.last_schedule_time?b`<span class="last-schedule"
                  >Last: ${this._formatAgo(e.last_schedule_time)}</span
                >`:S}
          <div class="workload-actions">
            ${M(this.hass)?b`
                    <button
                      class="action-btn ${e.suspend?`start`:`suspend`}"
                      title=${e.suspend?`Resume schedule`:`Suspend schedule`}
                      ?disabled=${r}
                      @click=${()=>this._setCronJobSuspend(t,e,!e.suspend,n)}
                    >
                      <ha-icon
                        icon=${e.suspend?`mdi:play-circle-outline`:`mdi:pause-circle-outline`}
                      ></ha-icon>
                    </button>
                    <button
                      class="action-btn start"
                      title="Trigger now"
                      ?disabled=${r}
                      @click=${()=>this._callService(`start_workload`,{workload_name:e.name,namespace:e.namespace,workload_type:`CronJob`,entry_id:t},n)}
                    >
                      <ha-icon icon="mdi:play"></ha-icon>
                    </button>
                  `:S}
          </div>
        </div>
      </ha-card>
    `}_renderJobs(e,t){let n=t.filter(e=>this._matchesNamespace(e.namespace)&&this._matchesSearch(e.name)),r=this._statusFilter===`all`?n:n.filter(e=>this._statusFilter===`healthy`?e.state===`Complete`:this._statusFilter===`degraded`?e.state===`Failed`||e.failed>0&&e.state!==`Complete`:this._statusFilter!==`stopped`||e.state===`Suspended`);return r.length===0&&this._categoryFilter!==`all`?b`<div class="empty">No jobs match your filters.</div>`:r.length===0?S:b`
      <div class="category-section">
        <div
          class="category-header"
          role="button"
          tabindex="0"
          @click=${()=>this._toggleCategory(`jobs`)}
          @keydown=${e=>this._handleCategoryKeydown(e,`jobs`)}
        >
          <ha-icon icon="mdi:briefcase-check"></ha-icon>
          Jobs
          <span class="category-count">(${r.length})</span>
          <ha-icon
            class="category-chevron"
            icon="mdi:chevron-down"
            ?data-collapsed=${this._collapsedCategories.has(`jobs`)}
          ></ha-icon>
        </div>
        ${this._collapsedCategories.has(`jobs`)?S:r.map(t=>this._renderJobCard(e,t))}
      </div>
    `}_renderJobCard(e,t){let n=t.state??`Unknown`,r=Jt[n]??`pending`,i=t.failed>0;return b`
      <ha-card class="workload-card">
        <div class="workload-row">
          <div class="workload-info">
            <div class="workload-name">${t.name}</div>
            <div class="workload-namespace">${t.namespace}</div>
          </div>
          <span class="replica-info"> ${t.succeeded}/${t.completions} completed </span>
          ${t.active>0?b`<span class="badge badge-active">${t.active} active</span>`:S}
          ${i?b`<span class="badge badge-failed">${t.failed} failed</span>`:S}
          <span class="badge badge-${r}">${n}</span>
          ${t.start_time?b`<span class="last-schedule"
                  >Started: ${this._formatAgo(t.start_time)}</span
                >`:S}
          <div class="workload-actions">
            ${M(this.hass)?b`
                    <button
                      class="action-btn delete"
                      title="Delete Job"
                      ?disabled=${this._deletingJob}
                      @click=${()=>this._requestJobDelete(e,t)}
                    >
                      <ha-icon icon="mdi:delete-outline"></ha-icon>
                    </button>
                  `:S}
          </div>
        </div>
      </ha-card>
    `}_renderDetailLink(e,t,n){let r=()=>void this._openDetail({entry_id:e,kind:t,name:n.name,namespace:n.namespace});return b`<div
      class="workload-name workload-link"
      role="button"
      tabindex="0"
      title="Show details, pods and events"
      @click=${r}
      @keydown=${e=>{(e.key===`Enter`||e.key===` `)&&(e.preventDefault(),r())}}
    >
      ${n.name}
    </div>`}async _openDetail(e){this._detailTarget=e,this._detail=null,this._detailError=null,this._detailLoading=!0;let t=++this._detailRequest;try{let n=await this.hass.callWS({type:`kubernetes/workloads/describe`,...e});t===this._detailRequest&&(this._detail=n)}catch(e){t===this._detailRequest&&(this._detailError=P(e,`Failed to load workload details`))}finally{t===this._detailRequest&&(this._detailLoading=!1)}}_closeDetail(){this._detailTarget=null,this._detailRequest++}_goToPod(e){let t=this._detailTarget?.entry_id??``;this._closeDetail(),F(`${this.prefix}${this.clusterTarget(I(`/pods`,e),t)}`)}_renderDetailDialog(){let e=this._detailTarget,t=this._detail,n=t?.workload,r=this._closeDetail;return b`
      <div
        class="confirm-overlay"
        tabindex="-1"
        ${this._autofocusOverlay()}
        @click=${r}
        @keydown=${this._onOverlayKeydown(r)}
      >
        <div
          class="confirm-dialog detail-dialog"
          @click=${e=>e.stopPropagation()}
        >
          <h3>
            ${e.kind}
            <span class="confirm-ref">${e.namespace}/${e.name}</span>
          </h3>
          ${this._detailError?b`<div class="inline-error">${this._detailError}</div>`:S}
          ${this._detailLoading?b`<ha-spinner></ha-spinner>`:S}
          ${t&&n?b`
                  <div class="detail-section">
                    <h4>Summary</h4>
                    <dl class="detail-summary">
                      <dt>Replicas</dt>
                      <dd>
                        ${n.desired} desired · ${n.ready} ready · ${n.updated} updated ·
                        ${n.available} available
                      </dd>
                      <dt>Strategy</dt>
                      <dd>${n.strategy??`-`}</dd>
                      <dt>Selector</dt>
                      <dd>${n.selector??`-`}</dd>
                      <dt>Age</dt>
                      <dd>${N(n.creation_timestamp)}</dd>
                      ${n.conditions.length?b`<dt>Conditions</dt>
                              <dd>${xt(n.conditions)}</dd>`:S}
                    </dl>
                  </div>
                  <div class="detail-section">
                    <h4>Containers</h4>
                    <table class="detail-table containers-table">
                      <thead>
                        <tr>
                          <th>Name</th>
                          <th>Image</th>
                        </tr>
                      </thead>
                      <tbody>
                        ${n.containers.map(e=>b`<tr>
                              <td>${e.name}</td>
                              <td class="detail-message">${e.image}</td>
                            </tr>`)}
                      </tbody>
                    </table>
                  </div>
                  <div class="detail-section">
                    <h4>Pods (${n.pods.length})</h4>
                    ${this._renderDetailPods(n.pods)}
                  </div>
                  <div class="detail-section">
                    <h4>Events</h4>
                    ${St(t,e.kind)}
                  </div>
                `:S}
          <div class="confirm-actions">
            <button @click=${r}>Close</button>
          </div>
        </div>
      </div>
    `}_renderDetailPods(e){return e.length?b`
      <table class="detail-table pods-table">
        <thead>
          <tr>
            <th>Name</th>
            <th>Status</th>
            <th>Ready</th>
            <th>Restarts</th>
            <th>Node</th>
          </tr>
        </thead>
        <tbody>
          ${e.map(e=>b`<tr>
                <td>
                  <span
                    class="detail-pod-link"
                    role="button"
                    tabindex="0"
                    title="Show in the Pods tab"
                    @click=${()=>this._goToPod(e.name)}
                    @keydown=${t=>{(t.key===`Enter`||t.key===` `)&&(t.preventDefault(),this._goToPod(e.name))}}
                    >${e.name}</span
                  >
                </td>
                <td>${e.problem&&e.problem_reason?e.problem_reason:e.phase}</td>
                <td>${e.ready_containers}/${e.total_containers}</td>
                <td>${e.restart_count}</td>
                <td>${e.node_name??`-`}</td>
              </tr>`)}
        </tbody>
      </table>
    `:b`<div class="detail-note">No pods match the selector.</div>`}_openScaleDialog(e,t,n){this._scaleTarget={entry_id:e,workload_name:t.name,namespace:t.namespace,workload_type:n,current:t.replicas,hpa:t.hpa_managed?t.hpa_name??null:null},this._scaleValue=t.replicas}_cancelScale(){this._scaleTarget=null}async _confirmScale(){if(this._scaleTarget&&this._scaleValue!==null){this._scaling=!0;try{await this.hass.callService(`kubernetes`,`scale_workload`,{workload_name:this._scaleTarget.workload_name,namespace:this._scaleTarget.namespace,workload_type:this._scaleTarget.workload_type,entry_id:this._scaleTarget.entry_id,replicas:this._scaleValue}),this._scaleTarget=null,this._scheduleReload(2e3)}catch(e){this._actionError=P(e,`Failed to scale workload`),this._scaleTarget=null}finally{this._scaling=!1}}}_renderScaleDialog(){let e=this._scaleTarget;return b`
      <div
        class="confirm-overlay"
        tabindex="-1"
        ${this._autofocusOverlay()}
        @click=${this._scaling?S:this._cancelScale}
        @keydown=${this._onOverlayKeydown(this._scaling?S:this._cancelScale)}
      >
        <div class="confirm-dialog" @click=${e=>e.stopPropagation()}>
          <h3>Scale Workload</h3>
          <p>
            <span class="confirm-ref">${e.namespace}/${e.workload_name}</span>
          </p>
          ${e.hpa?b`<p class="hpa-warning">
                  Managed by HPA <strong>${e.hpa}</strong>, which reverts any other
                  count. Only scaling to 0 sticks; adjust the HPA's min/max replicas
                  instead.
                </p>`:S}
          <div class="scale-controls">
            <button
              class="scale-btn"
              ?disabled=${this._scaleValue===null||this._scaleValue<=0||this._scaling}
              @click=${()=>this._scaleValue!==null&&this._scaleValue--}
            >
              <ha-icon icon="mdi:minus"></ha-icon>
            </button>
            <input
              class="scale-input"
              type="number"
              min="0"
              .value=${this._scaleValue===null?``:String(this._scaleValue)}
              ?disabled=${this._scaling}
              @input=${e=>{let t=parseInt(e.target.value,10);this._scaleValue=!isNaN(t)&&t>=0?t:null}}
            />
            <button
              class="scale-btn"
              ?disabled=${this._scaleValue===null||this._scaling}
              @click=${()=>this._scaleValue!==null&&this._scaleValue++}
            >
              <ha-icon icon="mdi:plus"></ha-icon>
            </button>
          </div>
          <div class="confirm-actions">
            <button @click=${this._cancelScale} ?disabled=${this._scaling}>
              Cancel
            </button>
            <button
              class="scale-action"
              @click=${this._confirmScale}
              ?disabled=${this._scaling||this._scaleValue===null||this._scaleValue===e.current||e.hpa!==null&&this._scaleValue!==0}
            >
              ${this._scaling?`Scaling...`:`Scale`}
            </button>
          </div>
        </div>
      </div>
    `}_requestJobDelete(e,t){this._jobDeleteConfirm={entry_id:e,job_name:t.name,namespace:t.namespace}}_cancelJobDelete(){this._jobDeleteConfirm=null}async _confirmJobDelete(){if(this._jobDeleteConfirm){this._deletingJob=!0;try{await this.hass.callWS({type:`kubernetes/jobs/delete`,entry_id:this._jobDeleteConfirm.entry_id,job_name:this._jobDeleteConfirm.job_name,namespace:this._jobDeleteConfirm.namespace}),this._jobDeleteConfirm=null,await this._loadData()}catch(e){this._actionError=P(e,`Failed to delete job`),this._jobDeleteConfirm=null}finally{this._deletingJob=!1}}}_renderJobDeleteDialog(){let e=this._jobDeleteConfirm;return b`
      <div
        class="confirm-overlay"
        tabindex="-1"
        ${this._autofocusOverlay()}
        @click=${this._deletingJob?S:this._cancelJobDelete}
        @keydown=${this._onOverlayKeydown(this._deletingJob?S:this._cancelJobDelete)}
      >
        <div class="confirm-dialog" @click=${e=>e.stopPropagation()}>
          <h3>Delete Job</h3>
          <p>
            Are you sure you want to delete
            <span class="confirm-ref">${e.namespace}/${e.job_name}</span>?
            This action cannot be undone.
          </p>
          <div class="confirm-actions">
            <button @click=${this._cancelJobDelete} ?disabled=${this._deletingJob}>
              Cancel
            </button>
            <button
              class="delete-action"
              @click=${this._confirmJobDelete}
              ?disabled=${this._deletingJob}
            >
              ${this._deletingJob?`Deleting...`:`Delete`}
            </button>
          </div>
        </div>
      </div>
    `}};z([k()],Q.prototype,`_namespaceFilter`,void 0),z([k()],Q.prototype,`_categoryFilter`,void 0),z([k()],Q.prototype,`_statusFilter`,void 0),z([k()],Q.prototype,`_searchQuery`,void 0),z([k()],Q.prototype,`_actionInProgress`,void 0),z([k()],Q.prototype,`_actionError`,void 0),z([k()],Q.prototype,`_jobDeleteConfirm`,void 0),z([k()],Q.prototype,`_deletingJob`,void 0),z([k()],Q.prototype,`_collapsedCategories`,void 0),z([k()],Q.prototype,`_scaleTarget`,void 0),z([k()],Q.prototype,`_scaleValue`,void 0),z([k()],Q.prototype,`_scaling`,void 0),z([k()],Q.prototype,`_detailTarget`,void 0),z([k()],Q.prototype,`_detail`,void 0),z([k()],Q.prototype,`_detailLoading`,void 0),z([k()],Q.prototype,`_detailError`,void 0),Q=z([D(`k8s-workloads`)],Q);var $t=class extends B{constructor(...e){super(...e),this.pollMs=0,this.subscribe=!1,this.loadErrorFallback=`Failed to load configuration`,this.emptyMessage=`No Kubernetes entries configured.`}async fetchData(){let e=await this.hass.callWS({type:`kubernetes/config/list`});this._data=e}_navigateToIntegration(){window.open(`/config/integrations/integration/kubernetes`,`_blank`)}static{this.styles=[V,W,o`
      .entry-section {
        margin-bottom: 24px;
      }

      .entry-header {
        display: flex;
        align-items: center;
        gap: 12px;
        margin-bottom: 16px;
        flex-wrap: wrap;
      }

      .entry-name {
        font-size: 24px;
        font-weight: 500;
        color: var(--primary-text-color);
      }

      .cards-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
        gap: 16px;
        margin-bottom: 16px;
      }

      .settings-card {
        padding: 20px;
        border-radius: 12px;
      }

      .card-title {
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 16px;
        font-weight: 500;
        color: var(--primary-text-color);
        margin-bottom: 16px;
        --mdc-icon-size: 20px;
      }

      .card-title ha-icon {
        color: var(--primary-color);
      }

      .setting-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 8px 0;
        border-bottom: 1px solid var(--divider-color);
        font-size: 14px;
      }

      .setting-row:last-child {
        border-bottom: none;
      }

      .setting-label {
        color: var(--secondary-text-color);
      }

      .setting-value {
        color: var(--primary-text-color);
        font-weight: 500;
        text-align: right;
        max-width: 60%;
        word-break: break-all;
      }

      .setting-value-bool {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        --mdc-icon-size: 16px;
      }

      .bool-true {
        color: var(--success-color, #4caf50);
      }

      .bool-false {
        color: var(--secondary-text-color);
      }

      .namespace-tags {
        display: flex;
        flex-wrap: wrap;
        gap: 4px;
        justify-content: flex-end;
      }

      .ns-tag {
        padding: 2px 8px;
        border-radius: 4px;
        background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.1);
        color: var(--primary-color);
        font-size: 12px;
      }

      .actions-bar {
        display: flex;
        gap: 12px;
        margin-top: 16px;
        flex-wrap: wrap;
      }

      .settings-link-btn {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        cursor: pointer;
        padding: 8px 20px;
        border: 1px solid var(--divider-color);
        border-radius: 8px;
        background: transparent;
        color: var(--primary-text-color);
        font-size: 14px;
        transition:
          background 0.2s,
          border-color 0.2s;
        --mdc-icon-size: 18px;
      }

      .settings-link-btn:hover {
        background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.08);
        border-color: var(--primary-color);
        color: var(--primary-color);
      }
    `]}render(){let e=this.renderState(!this._data?.entries.length);return e===S?b`${this.renderStaleHint()}${this._data.entries.map(e=>this._renderEntry(e))}`:e}_renderEntry(e){return b`
      <div class="entry-section">
        <div class="entry-header">
          <span class="entry-name">${e.cluster_name}</span>
          ${this._renderHealthBadge(e.healthy)}
        </div>

        <div class="cards-grid">
          ${this._renderConnectionCard(e)} ${this._renderNamespaceCard(e)}
          ${this._renderTimingCard(e)} ${this._renderFeaturesCard(e)}
        </div>

        <div class="actions-bar">
          <button class="settings-link-btn" @click=${this._navigateToIntegration}>
            <ha-icon icon="mdi:cog"></ha-icon>
            Configure Integration
          </button>
        </div>
      </div>
    `}_renderHealthBadge(e){return e===!0?b`<span class="badge badge-healthy">Connected</span>`:e===!1?b`<span class="badge badge-unhealthy">Disconnected</span>`:b`<span class="badge badge-unknown">Unknown</span>`}_renderConnectionCard(e){return b`
      <ha-card class="settings-card">
        <div class="card-title">
          <ha-icon icon="mdi:connection"></ha-icon>
          Connection
        </div>
        <div class="setting-row">
          <span class="setting-label">Host</span>
          <span class="setting-value">${e.host}</span>
        </div>
        <div class="setting-row">
          <span class="setting-label">Port</span>
          <span class="setting-value">${e.port}</span>
        </div>
        <div class="setting-row">
          <span class="setting-label">Verify SSL</span>
          <span class="setting-value">${this._renderBool(e.verify_ssl)}</span>
        </div>
      </ha-card>
    `}_renderNamespaceCard(e){return b`
      <ha-card class="settings-card">
        <div class="card-title">
          <ha-icon icon="mdi:folder-multiple"></ha-icon>
          Namespaces
        </div>
        <div class="setting-row">
          <span class="setting-label">Monitor All</span>
          <span class="setting-value"
            >${this._renderBool(e.monitor_all_namespaces)}</span
          >
        </div>
        ${!e.monitor_all_namespaces&&e.namespaces.length>0?b`
                <div class="setting-row">
                  <span class="setting-label">Selected</span>
                  <span class="setting-value">
                    <div class="namespace-tags">
                      ${e.namespaces.map(e=>b`<span class="ns-tag">${e}</span>`)}
                    </div>
                  </span>
                </div>
              `:S}
        <div class="setting-row">
          <span class="setting-label">Device Grouping</span>
          <span class="setting-value"
            >${e.device_grouping_mode===`namespace`?`By Namespace`:`By Cluster`}</span
          >
        </div>
      </ha-card>
    `}_renderTimingCard(e){return b`
      <ha-card class="settings-card">
        <div class="card-title">
          <ha-icon icon="mdi:timer-cog"></ha-icon>
          Timing
        </div>
        <div class="setting-row">
          <span class="setting-label">Poll Interval</span>
          <span class="setting-value">${e.switch_update_interval}s</span>
        </div>
        <div class="setting-row">
          <span class="setting-label">Scale Cooldown</span>
          <span class="setting-value">${e.scale_cooldown}s</span>
        </div>
        <div class="setting-row">
          <span class="setting-label">Update Mode</span>
          <span class="setting-value"
            >${e.watch_enabled?`Watch (real-time)`:`Polling`}</span
          >
        </div>
      </ha-card>
    `}_renderFeaturesCard(e){return b`
      <ha-card class="settings-card">
        <div class="card-title">
          <ha-icon icon="mdi:flask"></ha-icon>
          Features
        </div>
        <div class="setting-row">
          <span class="setting-label">Sidebar Panel</span>
          <span class="setting-value">${this._renderBool(e.panel_enabled)}</span>
        </div>
        <div class="setting-row">
          <span class="setting-label">Admin-only Panel</span>
          <span class="setting-value">${this._renderBool(e.panel_admin_only)}</span>
        </div>
        <div class="setting-row">
          <span class="setting-label">Pod Logs (experimental)</span>
          <span class="setting-value">${this._renderBool(e.pod_logs_enabled)}</span>
        </div>
      </ha-card>
    `}_renderBool(e){return e?b`
        <span class="setting-value-bool bool-true">
          <ha-icon icon="mdi:check-circle"></ha-icon> Enabled
        </span>
      `:b`
      <span class="setting-value-bool bool-false">
        <ha-icon icon="mdi:close-circle-outline"></ha-icon> Disabled
      </span>
    `}};$t=z([D(`k8s-settings`)],$t);var en=[{id:`overview`,label:`Overview`,icon:`mdi:view-dashboard`},{id:`nodes`,label:`Nodes`,icon:`mdi:server`},{id:`workloads`,label:`Workloads`,icon:`mdi:application-cog`},{id:`pods`,label:`Pods`,icon:`mdi:cube-outline`},{id:`network`,label:`Network`,icon:`mdi:lan`},{id:`storage`,label:`Storage`,icon:`mdi:harddisk`},{id:`events`,label:`Events`,icon:`mdi:alert-outline`},{id:`settings`,label:`Settings`,icon:`mdi:cog`}],$=class extends E{constructor(...e){super(...e),this.narrow=!1}get _tab(){let e=this.route?.path.split(`/`)[1];return en.find(t=>t.id===e)?.id??`overview`}firstUpdated(e){He()}_handleTabChange(e){F(`${this.route.prefix}${e===`overview`?``:`/${e}`}`)}_toggleSidebar(){this.dispatchEvent(new Event(`hass-toggle-menu`,{bubbles:!0,composed:!0}))}static{this.styles=o`
    :host {
      display: flex;
      flex-direction: column;
      height: 100%;
      /* Theme-wide panel background (HA 2026.11+); older versions fall back. */
      background: var(--ha-panel-background, var(--primary-background-color));
      color: var(--primary-text-color);
    }

    .toolbar {
      display: flex;
      align-items: center;
      height: 56px;
      padding: 0 16px;
      background: var(--app-header-background-color, var(--primary-color));
      color: var(--app-header-text-color, var(--text-primary-color, #fff));
      font-size: 20px;
      box-sizing: border-box;
    }

    .toolbar h1 {
      margin: 0;
      font-size: 20px;
      font-weight: 400;
      flex: 1;
    }

    .menu-btn {
      display: none;
      cursor: pointer;
      margin-right: 8px;
      --mdc-icon-size: 24px;
    }

    :host([narrow]) .menu-btn {
      display: block;
    }

    .tab-bar {
      display: flex;
      border-bottom: 1px solid var(--divider-color);
      overflow-x: auto;
      scrollbar-width: none;
    }

    .tab-bar::-webkit-scrollbar {
      display: none;
    }

    .tab {
      display: flex;
      align-items: center;
      gap: 6px;
      padding: 12px 20px;
      cursor: pointer;
      font-size: 14px;
      color: var(--secondary-text-color);
      border-bottom: 2px solid transparent;
      white-space: nowrap;
      transition:
        color 0.2s,
        border-color 0.2s;
      user-select: none;
      --mdc-icon-size: 20px;
    }

    .tab:hover {
      color: var(--primary-text-color);
    }

    .tab[active] {
      color: var(--primary-color);
      border-bottom-color: var(--primary-color);
    }

    .content {
      padding: 16px;
      overflow-y: auto;
      flex: 1;
      box-sizing: border-box;
    }
  `}render(){return b`
      <div class="toolbar">
        <div
          class="menu-btn"
          role="button"
          tabindex="0"
          @click=${this._toggleSidebar}
          @keydown=${e=>{(e.key===`Enter`||e.key===` `)&&(e.preventDefault(),this._toggleSidebar())}}
        >
          <ha-icon icon="mdi:menu"></ha-icon>
        </div>
        <h1>Kubernetes</h1>
      </div>
      <div class="tab-bar">
        ${en.map(e=>b`
            <div
              class="tab"
              role="button"
              tabindex="0"
              ?active=${this._tab===e.id}
              @click=${()=>this._handleTabChange(e.id)}
              @keydown=${t=>{(t.key===`Enter`||t.key===` `)&&(t.preventDefault(),this._handleTabChange(e.id))}}
            >
              <ha-icon icon=${e.icon}></ha-icon>
              <span>${e.label}</span>
            </div>
          `)}
      </div>
      <div class="content">${this._renderActiveTab()}</div>
    `}_renderActiveTab(){switch(this._tab){case`overview`:return b`<k8s-overview
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-overview>`;case`nodes`:return b`<k8s-nodes-table
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-nodes-table>`;case`pods`:return b`<k8s-pods-table
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-pods-table>`;case`workloads`:return b`<k8s-workloads
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-workloads>`;case`network`:return b`<k8s-network
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-network>`;case`storage`:return b`<k8s-storage
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-storage>`;case`events`:return b`<k8s-events
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-events>`;case`settings`:return b`<k8s-settings
          .hass=${this.hass}
          .prefix=${this.route.prefix}
        ></k8s-settings>`}}};z([O({attribute:!1})],$.prototype,`hass`,void 0),z([O({type:Boolean,reflect:!0})],$.prototype,`narrow`,void 0),z([O({attribute:!1})],$.prototype,`route`,void 0),z([O({attribute:!1})],$.prototype,`panel`,void 0),$=z([D(`kubernetes-panel`)],$);export{$ as KubernetesPanel};