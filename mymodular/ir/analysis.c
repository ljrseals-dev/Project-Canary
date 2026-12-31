#include "ir/analysis.h"
#include <stdlib.h>
#include <string.h>

static const ir_cfg_t *cached_cfg;
static ir_func_t *cached_cfg_fn;
static const ir_live_t *cached_live;
static ir_func_t *cached_live_fn;

static void free_cfg(const ir_cfg_t *cfg) {
    if (!cfg) return;
    if (cfg->succ) {
        for (int b=0;b<cfg->ns;b++) free(cfg->succ[b]);
        free(cfg->succ);
    }
    free((void *)cfg->reach);
    free((void *)cfg);
}
static void free_live(const ir_live_t *live) {
    if (!live) return;
    free(live->out);
    free((void *)live);
}
void ir_invalidate(ir_func_t *fn, unsigned mask) {
    if ((mask&AN_CFG) && cached_cfg_fn==fn) {
        free_cfg(cached_cfg); cached_cfg=NULL; cached_cfg_fn=NULL;
    }
    if ((mask&AN_LIVE) && cached_live_fn==fn) {
        free_live(cached_live); cached_live=NULL; cached_live_fn=NULL;
    }
}
static int successors(ir_block_t *blk, int out[2]) {
    for (int i=0;i<blk->n;i++) {
        ir_instr_t *in=&blk->ins[i];
        if (in->op==IR_BR) { out[0]=in->target[0]; return 1; }
        if (in->op==IR_BRCOND) { out[0]=in->target[0]; out[1]=in->target[1]; return 2; }
        if (in->op==IR_RET) return 0;
    }
    return 0;
}
const ir_cfg_t *ir_get_cfg(ir_func_t *fn) {
    if (cached_cfg && cached_cfg_fn==fn) return cached_cfg;
    free_cfg(cached_cfg); cached_cfg=NULL; cached_cfg_fn=NULL;
    ir_cfg_t *cfg=xcalloc(1,sizeof *cfg);
    cfg->ns=fn->nblocks;
    cfg->succ=xcalloc((size_t)fn->nblocks,sizeof *cfg->succ);
    cfg->reach=xcalloc((size_t)fn->nblocks,1);
    for (int b=0;b<fn->nblocks;b++) {
        int targets[2], n=successors(fn->blocks[b],targets);
        cfg->succ[b]=xcalloc((size_t)(n?n:1),sizeof(int));
        for (int k=0;k<n;k++) cfg->succ[b][k]=targets[k];
    }
    if (fn->nblocks>0) {
        int *stack=xmalloc(sizeof(int)*(size_t)fn->nblocks), sp=0;
        cfg->reach[0]=1; stack[sp++]=0;
        while (sp) {
            int b=stack[--sp], targets[2];
            int n=successors(fn->blocks[b],targets);
            for (int k=0;k<n;k++) {
                int t=targets[k];
                if (t>=0 && t<fn->nblocks && !cfg->reach[t]) {
                    cfg->reach[t]=1; stack[sp++]=t;
                }
            }
        }
        free(stack);
    }
    cached_cfg=cfg; cached_cfg_fn=fn;
    return cfg;
}
const ir_live_t *ir_get_live(ir_func_t *fn) {
    if (cached_live && cached_live_fn==fn) return cached_live;
    free_live(cached_live); cached_live=NULL; cached_live_fn=NULL;
    const ir_cfg_t *cfg=ir_get_cfg(fn);
    int n=fn->nblocks, words=(fn->nvregs+31)/32;
    if (words<1) words=1;
    size_t cells=(size_t)n*(size_t)words;
    bits_t *in=xcalloc(cells,sizeof(bits_t));
    bits_t *out=xcalloc(cells,sizeof(bits_t));
    bits_t *use=xcalloc(cells,sizeof(bits_t));
    bits_t *def=xcalloc(cells,sizeof(bits_t));
    for (int b=0;b<n;b++) {
        bits_t *u=use+(size_t)b*words, *d=def+(size_t)b*words;
        ir_block_t *blk=fn->blocks[b];
        for (int i=0;i<blk->n;i++) {
            ir_instr_t *ins=&blk->ins[i];
            for (int k=0;k<ir_instr_nuses(ins);k++) {
                ir_val_t *v=ir_instr_use(ins,k);
                if (v && v->kind==VAL_REG && v->v>=0 && v->v<fn->nvregs && !bit_get(d,v->v))
                    bit_set(u,v->v);
            }
            int dv=ir_instr_def(ins);
            if (dv>=0 && dv<fn->nvregs) bit_set(d,dv);
        }
    }
    int changed=1;
    while (changed) {
        changed=0;
        for (int b=n-1;b>=0;b--) {
            bits_t *bo=out+(size_t)b*words, *bi=in+(size_t)b*words;
            bits_t next[2], nnext=successors(fn->blocks[b],next);
            bits_t *u=use+(size_t)b*words, *d=def+(size_t)b*words;
            for (int w=0;w<words;w++) {
                bits_t new_out=0;
                for (int k=0;k<nnext;k++) {
                    int target=(int)next[k];
                    if (target>=0 && target<n) new_out |= in[(size_t)target*words+w];
                }
                bits_t new_in=u[w] | (new_out & ~d[w]);
                if (bo[w]!=new_out || bi[w]!=new_in) changed=1;
                bo[w]=new_out; bi[w]=new_in;
            }
        }
    }
    free(in); free(use); free(def);
    ir_live_t *live=xcalloc(1,sizeof *live);
    live->words=words; live->out=out;
    cached_live=live; cached_live_fn=fn;
    return live;
}
