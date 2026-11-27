import url from "core-js-pure/actual/url/index.js";
import parameters from "core-js-pure/actual/url-search-params/index.js";

/*//////////////////////////////////////////////////////////////////////*/

if (typeof globalThis.URL !== "function") {
    globalThis.URL = url;
}
if (typeof globalThis.URLSearchParams !== "function") {
    globalThis.URLSearchParams = parameters;
}
