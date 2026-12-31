#include "ir/module.h"
#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static char *skip_ws(char *p) { while (*p && isspace((unsigned char)*p)) p++; return p; }
static int fail(char *err, size_t n, int line, const char *why) {
    return set_err(err, n, "IR:%d: %s", line, why);
}
static int value(char **pp, ir_val_t *out) {
    char *p = skip_ws(*pp), *end;
    if (*p == '%') {
        long v = strtol(p + 1, &end, 10);
        if (end == p + 1 || v < 0 || v > INT_MAX) return -1;
        out->kind = VAL_REG; out->v = (int32_t)v; *pp = end; return 0;
    }
    if (*p == '_') { out->kind = VAL_NONE; out->v = 0; *pp = p + 1; return 0; }
    errno = 0;
    long v = strtol(p, &end, 0);
    if (end == p || errno == ERANGE || v < INT32_MIN || v > INT32_MAX) return -1;
    out->kind = VAL_IMM; out->v = (int32_t)v; *pp = end; return 0;
}
static int expect_char(char **pp, char c) {
    char *p = skip_ws(*pp);
    if (*p != c) return -1;
    *pp = p + 1; return 0;
}
static int block_id(char **pp, int *id) {
    char *p = skip_ws(*pp), *end;
    if (*p != 'B') return -1;
    p++;
    long v = strtol(p, &end, 10);
    if (end == p || v < 0 || v > INT_MAX) return -1;
    *id = (int)v; *pp = end; return 0;
}
static int opcode(const char *s, ir_opcode_t *op) {
    static const struct { const char *name; ir_opcode_t op; } map[] = {
        {"const",IR_CONST},{"mov",IR_MOV},{"neg",IR_NEG},{"not",IR_NOT},
        {"add",IR_ADD},{"sub",IR_SUB},{"mul",IR_MUL},{"div",IR_DIV},{"mod",IR_MOD},
        {"and",IR_AND},{"or",IR_OR},{"xor",IR_XOR},{"shl",IR_SHL},{"shr",IR_SHR},
        {"lt",IR_LT},{"gt",IR_GT},{"le",IR_LE},{"ge",IR_GE},{"eq",IR_EQ},{"ne",IR_NE},
        {"br",IR_BR},{"brcond",IR_BRCOND},{"ret",IR_RET},{"call",IR_CALL},
        {"load",IR_LOAD},{"store",IR_STORE},{"alloc",IR_ALLOC}
    };
    for (size_t i=0;i<sizeof map/sizeof map[0];i++) if (!strcmp(s,map[i].name)) { *op=map[i].op; return 0; }
    return -1;
}
static int parse_instruction(char *p, ir_func_t *fn, ir_block_t *blk, char *err, size_t errsz, int line) {
    ir_instr_t in; memset(&in,0,sizeof in); in.dst=-1; in.target[0]=in.target[1]=-1;
    p=skip_ws(p);
    if (*p=='%') {
        ir_val_t d;
        if (value(&p,&d) || d.kind!=VAL_REG || expect_char(&p,'=')) return fail(err,errsz,line,"invalid destination");
        in.dst=d.v; p=skip_ws(p);
    }
    char opname[16]; size_t k=0;
    while (isalpha((unsigned char)*p) && k+1<sizeof opname) opname[k++]=*p++;
    opname[k]=0;
    if (!k || opcode(opname,&in.op)) return fail(err,errsz,line,"unknown instruction");
    p=skip_ws(p);
    if (in.op==IR_BR) {
        if (block_id(&p,&in.target[0])) return fail(err,errsz,line,"invalid branch target");
    } else if (in.op==IR_BRCOND) {
        if (value(&p,&in.a) || strstr(p,"->")==NULL) return fail(err,errsz,line,"invalid conditional branch");
        p=strstr(p,"->")+2;
        if (block_id(&p,&in.target[0]) || expect_char(&p,',') || block_id(&p,&in.target[1])) return fail(err,errsz,line,"invalid conditional targets");
    } else if (in.op==IR_RET) {
        if (*p && value(&p,&in.a)) return fail(err,errsz,line,"invalid return value");
        if (!*p) in.a=vnone();
    } else if (in.op==IR_CALL) {
        if (*p!='@') return fail(err,errsz,line,"call requires @callee");
        p++;
        char name[128]; k=0;
        while ((isalnum((unsigned char)*p)||*p=='_'||*p=='.') && k+1<sizeof name) name[k++]=*p++;
        name[k]=0; if (!k || expect_char(&p,'(')) return fail(err,errsz,line,"invalid call target");
        in.callee=xstrdup(name); in.args=xcalloc(16,sizeof(ir_val_t));
        if (skip_ws(p)[0]!=')') {
            do { if (in.nargs==16 || value(&p,&in.args[in.nargs++])) { free(in.callee); free(in.args); return fail(err,errsz,line,"invalid call arguments"); } }
            while (expect_char(&p,',')==0);
        }
        if (expect_char(&p,')')) { free(in.callee); free(in.args); return fail(err,errsz,line,"unterminated call"); }
    } else if (in.op==IR_STORE) {
        if (value(&p,&in.a) || expect_char(&p,'[') || value(&p,&in.b) || expect_char(&p,']') || expect_char(&p,'=' ) || value(&p,&in.c))
            return fail(err,errsz,line,"invalid store");
    } else if (in.op==IR_CONST || in.op==IR_MOV || in.op==IR_NEG || in.op==IR_NOT || in.op==IR_ALLOC) {
        if (value(&p,&in.a)) return fail(err,errsz,line,"invalid unary operand");
    } else if (in.op==IR_LOAD || (ir_op_flags(in.op)&OPF_BINARY)) {
        if (value(&p,&in.a) || expect_char(&p,',') || value(&p,&in.b)) return fail(err,errsz,line,"invalid operands");
    }
    if (*skip_ws(p)) { free(in.callee); free(in.args); return fail(err,errsz,line,"trailing instruction text"); }
    if ((in.op==IR_BR || in.op==IR_BRCOND || in.op==IR_RET || in.op==IR_STORE) && in.dst!=-1) {
        free(in.callee); free(in.args); return fail(err,errsz,line,"terminator/store cannot define a register");
    }
    if ((in.op!=IR_BR && in.op!=IR_BRCOND && in.op!=IR_RET && in.op!=IR_STORE && in.op!=IR_CALL) && in.dst<0) {
        free(in.callee); free(in.args); return fail(err,errsz,line,"value instruction requires a destination");
    }
    if (in.dst >= 0) {
        if (in.dst == INT_MAX) { free(in.callee); free(in.args); return fail(err,errsz,line,"destination register is too large"); }
        if (fn->nvregs <= in.dst) fn->nvregs = in.dst + 1;
    }
    ir_block_append(blk,in); return 0;
}
int ir_parse_module(const char *src, ir_module_t *m, char *err, size_t errsz) {
    if (!src || !m) return set_err(err,errsz,"IR: null input");
    char *copy=xstrdup(src), *cur=copy;
    ir_func_t *fn=NULL; ir_block_t *blk=NULL; int line=0, rc=0;
    while (*cur) {
        char *start=cur; while (*cur && *cur!='\n') cur++;
        if (*cur) *cur++=0; line++;
        char *p=skip_ws(start);
        if (!*p || *p=='#') continue;
        if (!fn) {
            char name[128]; int np=-1, used=0;
            if (sscanf(p,"func %127[^ (](%d params) {%n",name,&np,&used)!=2 || np<0 || np>16 || *skip_ws(p+used)) { rc=fail(err,errsz,line,"expected function header"); break; }
            if (ir_module_find(m,name)) { rc=fail(err,errsz,line,"duplicate function"); break; }
            fn=ir_func_new(m,name,np); blk=NULL; continue;
        }
        if (*p=='}') { if (*skip_ws(p+1)) { rc=fail(err,errsz,line,"trailing function text"); break; } fn=NULL; blk=NULL; continue; }
        if (*p=='B') {
            int id; char *q=p;
            if (block_id(&q,&id) || expect_char(&q,':') || *skip_ws(q)) { rc=fail(err,errsz,line,"invalid block label"); break; }
            if (id!=fn->nblocks) { rc=fail(err,errsz,line,"block labels must be sequential from B0"); break; }
            ir_func_new_block(fn); blk=fn->blocks[id]; continue;
        }
        if (!blk) { rc=fail(err,errsz,line,"instruction outside a block"); break; }
        if (parse_instruction(p,fn,blk,err,errsz,line)) { rc=-1; break; }
    }
    if (!rc && fn) rc=fail(err,errsz,line,"unterminated function");
    free(copy); return rc;
}
