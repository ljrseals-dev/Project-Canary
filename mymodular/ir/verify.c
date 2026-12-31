#include "ir/module.h"
#include <string.h>

static int bad(char *err, size_t n, const char *fn, int b, int i, const char *why) {
    return set_err(err,n,"%s: block %d instruction %d: %s",fn,b,i,why);
}
static int valid_value(ir_val_t v, ir_func_t *fn, int allow_none) {
    if (v.kind==VAL_NONE) return allow_none;
    if (v.kind==VAL_IMM) return 1;
    return v.kind==VAL_REG && v.v>=0 && v.v<fn->nvregs;
}
int ir_verify_module(ir_module_t *m, char *err, size_t errsz) {
    if (!m) return set_err(err,errsz,"null module");
    for (int f=0;f<m->nfuncs;f++) {
        ir_func_t *fn=m->funcs[f];
        if (!fn || !fn->name || fn->nparams<0 || fn->nparams>16 || fn->nblocks<=0)
            return set_err(err,errsz,"function %d: invalid function structure",f);
        if (fn->nvregs<fn->nparams || fn->nvregs>1000000)
            return set_err(err,errsz,"%s: invalid register count",fn->name);
        for (int b=0;b<fn->nblocks;b++) {
            ir_block_t *blk=fn->blocks[b];
            if (!blk) return set_err(err,errsz,"%s: null block %d",fn->name,b);
            if (blk->n==0) return bad(err,errsz,fn->name,b,0,"empty basic block");
            ir_opcode_t tail=blk->ins[blk->n-1].op;
            if (tail!=IR_BR && tail!=IR_BRCOND && tail!=IR_RET)
                return bad(err,errsz,fn->name,b,blk->n-1,"basic block has no terminator");
            for (int i=0;i<blk->n;i++) {
                ir_instr_t *in=&blk->ins[i];
                if (in->op<IR_CONST || in->op>IR_ALLOC)
                    return bad(err,errsz,fn->name,b,i,"unknown opcode");
                int d=ir_instr_def(in);
                if (d>=0 && (d>=fn->nvregs || d<0))
                    return bad(err,errsz,fn->name,b,i,"destination register out of range");
                int uses=ir_instr_nuses(in);
                for (int u=0;u<uses;u++) {
                    ir_val_t *v=ir_instr_use(in,u);
                    if (!v || !valid_value(*v,fn,in->op==IR_RET && u==0))
                        return bad(err,errsz,fn->name,b,i,"operand register out of range or missing");
                }
                if (in->op==IR_BR || in->op==IR_BRCOND) {
                    if (in->target[0]<0 || in->target[0]>=fn->nblocks)
                        return bad(err,errsz,fn->name,b,i,"bad first branch target");
                    if (in->op==IR_BRCOND && (in->target[1]<0 || in->target[1]>=fn->nblocks))
                        return bad(err,errsz,fn->name,b,i,"bad second branch target");
                } else if (in->op==IR_RET) {
                } else if (in->op==IR_CALL) {
                    if (!in->callee || in->nargs<0 || in->nargs>16 || (in->nargs && !in->args))
                        return bad(err,errsz,fn->name,b,i,"invalid call record");
                    ir_func_t *callee=ir_module_find(m,in->callee);
                    if (strcmp(in->callee,"print") && !callee)
                        return bad(err,errsz,fn->name,b,i,"call to unknown function");
                    if (!strcmp(in->callee,"print") && in->nargs!=1)
                        return bad(err,errsz,fn->name,b,i,"print expects exactly one argument");
                    if (callee && callee->nparams!=in->nargs)
                        return bad(err,errsz,fn->name,b,i,"call argument count mismatch");
                } else if (in->op==IR_CONST) {
                    if (in->a.kind!=VAL_IMM)
                        return bad(err,errsz,fn->name,b,i,"constant instruction requires an immediate");
                } else if (in->op==IR_ALLOC) {
                    if (in->a.kind!=VAL_IMM || in->a.v<=0)
                        return bad(err,errsz,fn->name,b,i,"allocation size must be a positive constant");
                }
            }
        }
    }
    return 0;
}
