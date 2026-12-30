/* The runtime of the C backend of Pano.
 *
 * The runtime holds the values of the language, the scopes, the errors
 * and the operations of the core library.  The emitter writes a program
 * that uses this runtime, and the system compiler turns that program
 * into a binary.
 *
 * The values are a tagged union: null, a boolean, an integer, a float, a
 * string, a list, a dictionary, a function and a builtin.  The heap
 * objects live in an arena that is released when the program ends, so
 * there is one owner and no cycles to chase.
 *
 * The errors use `setjmp` and `longjmp`: the handler stack is global,
 * so a `try` in a function catches the error of the function it calls,
 * exactly like the register machine does.
 */

#ifndef PANO_C_RUNTIME_H
#define PANO_C_RUNTIME_H

#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stdarg.h>
#include <math.h>
#include <setjmp.h>
#include <ctype.h>
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <time.h>
#include <dirent.h>
#include <sys/stat.h>

/* ------------------------------------------------------------------ */
/* The values                                                          */
/* ------------------------------------------------------------------ */

typedef enum {
    PANO_NULL = 0,
    PANO_BOOL,
    PANO_INT,
    PANO_FLOAT,
    PANO_STR,
    PANO_LIST,
    PANO_DICT,
    PANO_SET,
    PANO_FUNC,
    PANO_BUILTIN,
    PANO_SECRET,
    PANO_STRUCT,
    PANO_BYTES,
    PANO_ERROR
} PanoTag;

typedef struct PanoEnv PanoEnv;
typedef struct PanoObj PanoObj;
typedef struct PanoValue PanoValue;

/* A function of the program takes the environment of the call, the
   arguments of the call and the keyword arguments of the call.  The
   arguments are bound in the frame of the function, so a function that
   makes no environment costs nothing but its frame. */
typedef PanoValue (*PanoFn)(PanoEnv *env, PanoValue *args, int argc,
                          PanoValue kwargs);
typedef PanoValue (*PanoBuiltinFn)(PanoValue *args, int count);

struct PanoValue {
    PanoTag tag;
    union {
        int64_t i;
        double f;
        int b;
        PanoObj *obj;
    } as;
};

typedef struct PanoParam {
    const char *name;
    int kind;              /* 0 = positional, 1 = vararg, 2 = kwarg, 3 = kwonly */
    int has_default;
    PanoFn default_code;
    int slot;              /* the slot of the frame, or -1 for the environment */
    int borrowed;          /* the value is not copied when it is bound */
} PanoParam;

struct PanoObj {
    PanoTag tag;
    int builtin_id;
    PanoFn fn;
    PanoBuiltinFn builtin;
    const char *name;
    PanoEnv *closure;
    const PanoParam *params;
    int param_count;
    int needs_env;         /* the function makes an environment for its call */
    int is_method;         /* the function receives its dict receiver first */
    size_t len;
    char *data;          /* the text of a string */
    size_t count;        /* the items of a list, the pairs of a dictionary */
    size_t cap;
    PanoValue *items;     /* the items of a list */
    PanoValue *keys;      /* the keys of a dictionary */
    PanoValue *values;    /* the values of a dictionary */
    int *index;          /* the open addressing table of the keys */
    int index_size;
    PanoValue secret;     /* the value that a secret holds */
    PanoValue err_code;   /* the code string of a typed error */
    PanoValue err_msg;    /* the message string of a typed error */
    const char **field_names;  /* the names of the fields of a struct */
    PanoValue *field_values;    /* the values of the fields of a struct */
};

#define PANO_VALUE(tag) ((PanoValue){ (tag), { 0 } })

static PanoValue pano_null_value(void) { return PANO_VALUE(PANO_NULL); }

static PanoValue pano_bool_value(int truth) {
    PanoValue value = PANO_VALUE(PANO_BOOL);
    value.as.b = truth ? 1 : 0;
    return value;
}

static PanoValue pano_int_value(int64_t number) {
    PanoValue value = PANO_VALUE(PANO_INT);
    value.as.i = number;
    return value;
}

static PanoValue pano_float_value(double number) {
    PanoValue value = PANO_VALUE(PANO_FLOAT);
    value.as.f = number;
    return value;
}

static PanoValue pano_obj_value(PanoObj *object) {
    PanoValue value = PANO_VALUE(object->tag);
    value.as.obj = object;
    return value;
}

/* The pending error of a frame that runs a `finally`. */
typedef struct PanoPending {
    PanoValue value;
    int has;
} PanoPending;

/* The iterator of a loop. */
typedef struct PanoIter {
    PanoValue *items;
    size_t count;
    size_t at;
    int is_string;
    PanoObj *text;
    int is_object;        /* the iterator answers 'next' */
    PanoValue object;      /* the value of the iterator protocol */
} PanoIter;

/* ------------------------------------------------------------------ */
/* The arena                                                           */
/* ------------------------------------------------------------------ */

typedef struct PanoArenaBlock {
    struct PanoArenaBlock *next;
    void *data;
} PanoArenaBlock;

/* The arena of the thread.  A task of the program runs on a thread of
   its own, and it allocates in an arena of its own, so a lock is not
   taken on every allocation.  When the thread of a task ends, its arena
   moves to the list of the ended tasks: the value a task made is still
   there for the task that joins it. */
static _Thread_local PanoArenaBlock *pano_thread_arena = NULL;
static pthread_mutex_t pano_arena_lock = PTHREAD_MUTEX_INITIALIZER;
static PanoArenaBlock *pano_ended_arena = NULL;
static pthread_key_t pano_arena_key;
static int pano_arena_key_made = 0;

static void pano_arena_migrate(void) {
    PanoArenaBlock *block;
    if (pano_thread_arena == NULL) {
        return;
    }
    pthread_mutex_lock(&pano_arena_lock);
    block = pano_thread_arena;
    while (block->next != NULL) {
        block = block->next;
    }
    block->next = pano_ended_arena;
    pano_ended_arena = pano_thread_arena;
    pano_thread_arena = NULL;
    pthread_mutex_unlock(&pano_arena_lock);
}

static void pano_arena_thread_end(void *value) {
    (void)value;
    pano_arena_migrate();
}

static void pano_arena_init_thread(void) {
    if (!pano_arena_key_made) {
        if (pthread_key_create(&pano_arena_key, pano_arena_thread_end) == 0) {
            pano_arena_key_made = 1;
        }
    }
    if (pano_arena_key_made) {
        pthread_setspecific(pano_arena_key, (void *)&pano_arena_key_made);
    }
}

static void *pano_alloc(size_t size) {
    PanoArenaBlock *block = (PanoArenaBlock *)malloc(sizeof(PanoArenaBlock));
    void *data = calloc(1, size ? size : 1);
    if (!block || !data) {
        fprintf(stderr, "error: out of memory\n");
        exit(1);
    }
    block->data = data;
    block->next = pano_thread_arena;
    pano_thread_arena = block;
    return data;
}

static void pano_arena_release(void) {
    PanoArenaBlock *block;
    pano_arena_migrate();
    pthread_mutex_lock(&pano_arena_lock);
    block = pano_ended_arena;
    while (block) {
        PanoArenaBlock *next = block->next;
        free(block->data);
        free(block);
        block = next;
    }
    pano_ended_arena = NULL;
    pthread_mutex_unlock(&pano_arena_lock);
}

static PanoObj *pano_new_obj(PanoTag tag) {
    PanoObj *object = (PanoObj *)pano_alloc(sizeof(PanoObj));
    object->tag = tag;
    return object;
}

/* ------------------------------------------------------------------ */
/* The picture of a failure                                            */
/* ------------------------------------------------------------------ */

/* The emitter writes the lines of the program and the table of the
 * hints, so a failure of the native backend has the same picture as a
 * failure of the machine. */
typedef struct PanoHint {
    const char *pattern;
    const char *hint;
} PanoHint;

extern const char *const pano_source_file;
extern const char *const pano_source_lines[];
extern const int pano_source_line_count;
extern const PanoHint pano_hints[];

/* The position of the source.  The line and the column have their own
   place, and not one word that holds the two of them: the compiler of the
   system keeps the values of a loop in the registers of the machine when
   the two places are written apart, and the loop of a program is the place
   where the speed matters most. */
static _Thread_local int pano_error_line = 0;
static _Thread_local int pano_error_col = 0;

/* Write the position of the source before an instruction that can fail. */
static void pano_at(int line, int col) {
    pano_error_line = line;
    pano_error_col = col;
}

/* The advice of the error, or NULL when the error has none.  The table is
 * matched in order and the first pattern that is in the message wins. */
static const char *pano_hint_for(const char *message) {
    int i;
    for (i = 0; pano_hints[i].pattern != NULL; i++) {
        if (strstr(message, pano_hints[i].pattern) != NULL) {
            return pano_hints[i].hint;
        }
    }
    return NULL;
}

/* Print the error of a program that ends: the message, the place of the
 * source and the advice. */
static void pano_report_error(const char *message) {
    char number[32];
    const char *hint;
    const char *file;
    int i;
    int pad;
    int line;
    int col;

    fprintf(stderr, "error: %s\n", message);
    line = pano_error_line;
    col = pano_error_col;
    if (line > 0 && line <= pano_source_line_count) {
        file = getenv("PANO_SOURCE_FILE");
        if (file == NULL || file[0] == '\0') {
            file = pano_source_file;
        }
        snprintf(number, sizeof(number), "%d", line);
        pad = (int)strlen(number);
        fprintf(stderr, "  --> %s:%d:%d\n", file, line, col);
        fprintf(stderr, " %*s |\n", pad, "");
        fprintf(stderr, " %s | %s\n", number, pano_source_lines[line - 1]);
        fprintf(stderr, " %*s | ", pad, "");
        for (i = 1; i < col; i++) {
            fputc(' ', stderr);
        }
        fputs("^\n", stderr);
    }
    hint = pano_hint_for(message);
    if (hint != NULL) {
        fprintf(stderr, "  hint: %s\n", hint);
    }
}

/* ------------------------------------------------------------------ */
/* The errors                                                          */
/* ------------------------------------------------------------------ */

typedef struct PanoHandler {
    jmp_buf buf;
    int kind;              /* 0 = catch, 1 = finally */
    PanoEnv *env;
    struct PanoHandler *prev;
} PanoHandler;

static _Thread_local PanoHandler *pano_handler = NULL;
static _Thread_local char pano_error_message[8192];

static void pano_throw(const char *format, ...) {
    va_list args;
    va_start(args, format);
    vsnprintf(pano_error_message, sizeof(pano_error_message), format, args);
    va_end(args);
    if (!pano_handler) {
        pano_report_error(pano_error_message);
        pano_arena_release();
        exit(1);
    }
    longjmp(pano_handler->buf, 1);
}

static PanoHandler *pano_handler_push(int kind, PanoEnv *env) {
    PanoHandler *handler = (PanoHandler *)pano_alloc(sizeof(PanoHandler));
    handler->kind = kind;
    handler->env = env;
    handler->prev = pano_handler;
    pano_handler = handler;
    return handler;
}

static void pano_handler_pop(void) {
    if (pano_handler) {
        pano_handler = pano_handler->prev;
    }
}

/* ------------------------------------------------------------------ */
/* The scopes                                                          */
/* ------------------------------------------------------------------ */

typedef struct PanoBinding {
    const char *name;
    PanoValue value;
    int mutable;
    int deleted;
} PanoBinding;

struct PanoEnv {
    PanoEnv *parent;
    PanoBinding *entries;
    int count;
    int cap;
    int *table;            /* the open addressing table of the names */
    int table_size;
};

static PanoEnv *pano_env_new(PanoEnv *parent) {
    PanoEnv *env = (PanoEnv *)pano_alloc(sizeof(PanoEnv));
    env->parent = parent;
    env->cap = 8;
    env->entries = (PanoBinding *)pano_alloc(sizeof(PanoBinding) * env->cap);
    env->table_size = 16;
    env->table = (int *)pano_alloc(sizeof(int) * env->table_size);
    for (int index = 0; index < env->table_size; index++) {
        env->table[index] = -1;
    }
    return env;
}

static size_t pano_hash_name(const char *name) {
    size_t hash = 1469598103934665603u;
    while (*name) {
        hash ^= (unsigned char)*name++;
        hash *= 1099511628211u;
    }
    return hash;
}

/* The copy of a value.  A struct is a value type, so a copy of a struct
 * is a new struct with the same fields.  Every other value is shared. */
static PanoValue pano_copy_value(PanoValue value);
static const char *pano_type_name(PanoValue value);

/* The size of the table of an environment is always a power of two, so
 * the slot of a name is a mask and not a division.  A division costs
 * more than the rest of the lookup. */

static void pano_env_rehash(PanoEnv *env, int size) {
    int *table = (int *)pano_alloc(sizeof(int) * size);
    for (int index = 0; index < size; index++) {
        table[index] = -1;
    }
    size_t mask = (size_t)size - 1;
    for (int position = 0; position < env->count; position++) {
        if (env->entries[position].deleted) {
            continue;
        }
        size_t slot = pano_hash_name(env->entries[position].name) & mask;
        while (table[slot] != -1) {
            slot = (slot + 1) & mask;
        }
        table[slot] = position;
    }
    env->table = table;
    env->table_size = size;
}

static int pano_env_find(PanoEnv *env, const char *name) {
    size_t mask = (size_t)env->table_size - 1;
    size_t slot = pano_hash_name(name) & mask;
    while (env->table[slot] != -1) {
        PanoBinding *binding = &env->entries[env->table[slot]];
        if (!binding->deleted && strcmp(binding->name, name) == 0) {
            return env->table[slot];
        }
        slot = (slot + 1) & mask;
    }
    return -1;
}

static void pano_env_set(PanoEnv *env, const char *name, PanoValue value,
                        int mutable) {
    int position = pano_env_find(env, name);
    if (position >= 0) {
        env->entries[position].value = value;
        env->entries[position].mutable = mutable;
        return;
    }
    if (env->count == env->cap) {
        env->cap = env->cap * 2;
        PanoBinding *entries =
            (PanoBinding *)pano_alloc(sizeof(PanoBinding) * env->cap);
        memcpy(entries, env->entries, sizeof(PanoBinding) * env->count);
        env->entries = entries;
    }
    env->entries[env->count].name = name;
    env->entries[env->count].value = value;
    env->entries[env->count].mutable = mutable;
    env->count++;
    if (env->count * 2 >= env->table_size) {
        pano_env_rehash(env, env->table_size * 2);
    } else {
        size_t mask = (size_t)env->table_size - 1;
        size_t slot = pano_hash_name(name) & mask;
        while (env->table[slot] != -1) {
            slot = (slot + 1) & mask;
        }
        env->table[slot] = env->count - 1;
    }
}

static PanoValue pano_env_get(PanoEnv *env, const char *name) {
    while (env) {
        int position = pano_env_find(env, name);
        if (position >= 0) {
            return env->entries[position].value;
        }
        env = env->parent;
    }
    pano_throw("undefined variable '%s'", name);
    return pano_null_value();
}

static void pano_env_define(PanoEnv *env, const char *name, PanoValue value,
                            int mutable) {
    /* A name holds a copy of the value, because a struct is a value
     * type: the program that holds the name and the program that made
     * the value do not share it. */
    pano_env_set(env, name, pano_copy_value(value), mutable);
}

static void pano_env_assign(PanoEnv *env, const char *name, PanoValue value) {
    while (env) {
        int position = pano_env_find(env, name);
        if (position >= 0) {
            if (!env->entries[position].mutable) {
                pano_throw("cannot assign to immutable variable '%s'", name);
            }
            env->entries[position].value = pano_copy_value(value);
            return;
        }
        env = env->parent;
    }
    pano_throw("undefined variable '%s'", name);
}

/* The `del` statement removes a name from the environment that holds it.
   The entry stays in the table, but it is marked, so the name is not
   found any more and the table keeps its shape. */
static void pano_env_delete(PanoEnv *env, const char *name) {
    while (env) {
        int position = pano_env_find(env, name);
        if (position >= 0) {
            env->entries[position].deleted = 1;
            env->entries[position].value = pano_null_value();
            return;
        }
        env = env->parent;
    }
    pano_throw("undefined variable '%s'", name);
}

/* ------------------------------------------------------------------ */
/* The modules                                                         */
/* ------------------------------------------------------------------ */

/* A module is linked into the program of the backend: its body is a
   function of the program, and the values it exports live in a table.
   The table is filled while the body runs, so an export sees the value
   the name has at the place of the export. */

typedef struct {
    const char *name;
    PanoValue value;
} PanoExport;

typedef struct {
    PanoExport *exports;
    int count;
    int cap;
} PanoModule;

/* The env of the builtins.  A module reads the names it does not bind
   from there, like the module of the machine does. */
static PanoEnv *pano_globals_env = NULL;

/* The module whose body is running.  Only one body runs at a time. */
static PanoModule *pano_current_module = NULL;

static PanoModule *pano_module_new(void) {
    PanoModule *module = (PanoModule *)pano_alloc(sizeof(PanoModule));
    module->cap = 8;
    module->count = 0;
    module->exports = (PanoExport *)pano_alloc(sizeof(PanoExport) * module->cap);
    return module;
}

static void pano_module_export(const char *name, PanoValue value) {
    if (!pano_current_module) {
        pano_throw("'export' is only allowed in modules");
    }
    PanoModule *module = pano_current_module;
    if (module->count == module->cap) {
        module->cap = module->cap * 2;
        PanoExport *exports =
            (PanoExport *)pano_alloc(sizeof(PanoExport) * module->cap);
        memcpy(exports, module->exports, sizeof(PanoExport) * module->count);
        module->exports = exports;
    }
    module->exports[module->count].name = name;
    module->exports[module->count].value = value;
    module->count++;
}

static PanoValue pano_module_lookup(PanoModule *module, const char *name,
                                  const char *path) {
    for (int index = 0; index < module->count; index++) {
        if (strcmp(module->exports[index].name, name) == 0) {
            return module->exports[index].value;
        }
    }
    pano_throw("module '%s' does not export '%s'", path, name);
    return pano_null_value();
}

/* ------------------------------------------------------------------ */
/* The strings                                                         */
/* ------------------------------------------------------------------ */

static PanoValue pano_str_new(const char *data, size_t len) {
    PanoObj *object = pano_new_obj(PANO_STR);
    object->len = len;
    object->data = (char *)pano_alloc(len + 1);
    if (len) {
        memcpy(object->data, data, len);
    }
    object->data[len] = '\0';
    return pano_obj_value(object);
}

static PanoValue pano_str_from_c(const char *text) {
    return pano_str_new(text, strlen(text));
}

static PanoValue pano_str_concat(PanoValue left, PanoValue right) {
    PanoObj *a = left.as.obj;
    PanoObj *b = right.as.obj;
    size_t len = a->len + b->len;
    char *data = (char *)pano_alloc(len + 1);
    memcpy(data, a->data, a->len);
    memcpy(data + a->len, b->data, b->len);
    data[len] = '\0';
    PanoObj *object = pano_new_obj(PANO_STR);
    object->len = len;
    object->data = data;
    return pano_obj_value(object);
}

/* ------------------------------------------------------------------ */
/* The byte buffers and typed errors                                   */
/* ------------------------------------------------------------------ */

/* A view onto an existing arena-allocated byte buffer (no copy). */
static PanoValue pano_bytes_view(char *data, size_t len) {
    PanoObj *object = pano_new_obj(PANO_BYTES);
    object->len = len;
    object->data = data;
    return pano_obj_value(object);
}

static PanoValue pano_bytes_concat(PanoValue left, PanoValue right) {
    PanoObj *a = left.as.obj;
    PanoObj *b = right.as.obj;
    size_t len = a->len + b->len;
    char *data = (char *)pano_alloc(len ? len : 1);
    if (a->len) {
        memcpy(data, a->data, a->len);
    }
    if (b->len) {
        memcpy(data + a->len, b->data, b->len);
    }
    PanoObj *object = pano_new_obj(PANO_BYTES);
    object->len = len;
    object->data = data;
    return pano_obj_value(object);
}

static PanoValue pano_error_new(PanoValue code, PanoValue message) {
    PanoObj *object = pano_new_obj(PANO_ERROR);
    object->err_code = code;
    object->err_msg = message;
    return pano_obj_value(object);
}

static char *pano_format_bytes(PanoObj *bytes, const char *prefix) {
    size_t prefix_len = strlen(prefix);
    size_t size = prefix_len + bytes->len * 5 + 2;
    char *out = (char *)pano_alloc(size);
    size_t at = prefix_len;
    memcpy(out, prefix, prefix_len);
    for (size_t index = 0; index < bytes->len; index++) {
        if (index) {
            out[at++] = ',';
            out[at++] = ' ';
        }
        unsigned int byte = (unsigned char)bytes->data[index];
        int written = snprintf(out + at, size - at, "%u", byte);
        if (written > 0) {
            at += (size_t)written;
        }
    }
    out[at++] = ']';
    out[at] = '\0';
    return out;
}

/* ------------------------------------------------------------------ */
/* The structs                                                         */
/* ------------------------------------------------------------------ */

/* A struct is a value type.  The value of a struct is copied when it
 * is put in a name, when it is given to a function and when it is the
 * answer of a function, so two names never share one struct.  The copy
 * is deep: a struct that holds a struct holds a copy of it. */

/* PANO_BYTES and PANO_ERROR are immutable value types; like other
 * non-struct values in values.py::copy_value, they are shared. */
static PanoValue pano_copy_value(PanoValue value) {
    if (value.tag != PANO_STRUCT) {
        return value;
    }
    PanoObj *object = value.as.obj;
    size_t count = object->count;
    PanoObj *copy = pano_new_obj(PANO_STRUCT);
    copy->name = object->name;
    copy->count = count;
    copy->cap = count;
    copy->field_names = object->field_names;
    copy->field_values =
        (PanoValue *)pano_alloc(sizeof(PanoValue) * (count ? count : 1));
    for (size_t index = 0; index < count; index++) {
        copy->field_values[index] = pano_copy_value(object->field_values[index]);
    }
    return pano_obj_value(copy);
}

static PanoValue pano_struct_new(const char *type_name, const char **names,
                                PanoValue *values, int count) {
    PanoObj *object = pano_new_obj(PANO_STRUCT);
    object->name = type_name;
    object->count = (size_t)count;
    object->cap = (size_t)count;
    object->field_names =
        (const char **)pano_alloc(sizeof(char *) * (count ? count : 1));
    object->field_values =
        (PanoValue *)pano_alloc(sizeof(PanoValue) * (count ? count : 1));
    for (int index = 0; index < count; index++) {
        object->field_names[index] = names[index];
        object->field_values[index] = pano_copy_value(values[index]);
    }
    return pano_obj_value(object);
}

static int pano_struct_field(PanoObj *object, const char *name) {
    for (size_t index = 0; index < object->count; index++) {
        if (strcmp(object->field_names[index], name) == 0) {
            return (int)index;
        }
    }
    return -1;
}

static PanoValue pano_dict_get_c(PanoObj *dict, const char *name);

static PanoValue pano_get_field(PanoValue value, const char *name) {
    if (value.tag == PANO_DICT) {
        return pano_dict_get_c(value.as.obj, name);
    }
    if (value.tag != PANO_STRUCT) {
        pano_throw("type '%s' has no field '%s'", pano_type_name(value), name);
    }
    PanoObj *object = value.as.obj;
    int index = pano_struct_field(object, name);
    if (index < 0) {
        pano_throw("unknown field '%s' on %s", name, object->name);
    }
    return object->field_values[index];
}

static void pano_set_field(PanoValue value, const char *name, PanoValue field) {
    if (value.tag != PANO_STRUCT) {
        pano_throw("type '%s' has no field '%s'", pano_type_name(value), name);
    }
    PanoObj *object = value.as.obj;
    int index = pano_struct_field(object, name);
    if (index < 0) {
        pano_throw("unknown field '%s' on %s", name, object->name);
    }
    object->field_values[index] = pano_copy_value(field);
}

/* The methods of the structs.  The table is filled when the program
 * runs an `impl` block, and the table of the machine is filled the same
 * way, so a method is found the same way under both. */

typedef struct PanoStructMethod {
    const char *type_name;
    const char *method;
    PanoFn fn;
    PanoEnv *closure;
} PanoStructMethod;

#define PANO_MAX_STRUCT_METHODS 256
static PanoStructMethod pano_struct_methods[PANO_MAX_STRUCT_METHODS];
static int pano_struct_method_count = 0;

static void pano_register_struct_method(const char *type_name, const char *method,
                                        PanoFn fn, PanoEnv *closure) {
    for (int index = 0; index < pano_struct_method_count; index++) {
        PanoStructMethod *entry = &pano_struct_methods[index];
        if (strcmp(entry->type_name, type_name) == 0 &&
            strcmp(entry->method, method) == 0) {
            entry->fn = fn;
            entry->closure = closure;
            return;
        }
    }
    if (pano_struct_method_count >= PANO_MAX_STRUCT_METHODS) {
        pano_throw("too many methods of structs");
    }
    PanoStructMethod *entry = &pano_struct_methods[pano_struct_method_count++];
    entry->type_name = type_name;
    entry->method = method;
    entry->fn = fn;
    entry->closure = closure;
}

static PanoFn pano_find_struct_method(const char *type_name, const char *method,
                                     PanoEnv **closure) {
    for (int index = 0; index < pano_struct_method_count; index++) {
        PanoStructMethod *entry = &pano_struct_methods[index];
        if (strcmp(entry->type_name, type_name) == 0 &&
            strcmp(entry->method, method) == 0) {
            if (closure != NULL) {
                *closure = entry->closure;
            }
            return entry->fn;
        }
    }
    return NULL;
}

/* ------------------------------------------------------------------ */
/* The lists and the dictionaries                                      */
/* ------------------------------------------------------------------ */

static PanoValue pano_list_new(void) {
    PanoObj *object = pano_new_obj(PANO_LIST);
    object->cap = 8;
    object->items = (PanoValue *)pano_alloc(sizeof(PanoValue) * object->cap);
    return pano_obj_value(object);
}

static void pano_list_push(PanoObj *list, PanoValue item) {
    if (list->count == list->cap) {
        list->cap = list->cap * 2;
        PanoValue *items = (PanoValue *)pano_alloc(sizeof(PanoValue) * list->cap);
        memcpy(items, list->items, sizeof(PanoValue) * list->count);
        list->items = items;
    }
    list->items[list->count] = item;
    list->count++;
}

/* The room of a list that is filled at once.  A list of a million
   items has its room at once, so the list does not grow while it is
   filled, and the memory of the program does not double. */
static void pano_list_reserve(PanoObj *list, size_t count) {
    if (count <= list->cap) {
        return;
    }
    PanoValue *items = (PanoValue *)pano_alloc(sizeof(PanoValue) * count);
    memcpy(items, list->items, sizeof(PanoValue) * list->count);
    list->items = items;
    list->cap = count;
}

static PanoValue pano_dict_new(void) {
    PanoObj *object = pano_new_obj(PANO_DICT);
    object->cap = 8;
    object->keys = (PanoValue *)pano_alloc(sizeof(PanoValue) * object->cap);
    object->values = (PanoValue *)pano_alloc(sizeof(PanoValue) * object->cap);
    object->index_size = 16;
    object->index = (int *)pano_alloc(sizeof(int) * object->index_size);
    for (int index = 0; index < object->index_size; index++) {
        object->index[index] = -1;
    }
    return pano_obj_value(object);
}

static int pano_values_equal(PanoValue left, PanoValue right);
static double pano_as_double(PanoValue value);

/* The hash of a key.  Two keys that are the same key have the same
 * hash, so that a lookup finds them: a number is hashed as the double
 * of its value, because a whole number and a float that are the same
 * number are the same key.  A key that is not a number is hashed by its
 * own shape, so that a boolean and a number never share a slot by
 * accident. */
static size_t pano_hash_value(PanoValue value) {
    size_t hash = 1469598103934665603u;
    if (value.tag == PANO_STR) {
        PanoObj *text = value.as.obj;
        for (size_t index = 0; index < text->len; index++) {
            hash ^= (unsigned char)text->data[index];
            hash *= 1099511628211u;
        }
        return hash;
    }
    if (value.tag == PANO_INT || value.tag == PANO_FLOAT) {
        double number = pano_as_double(value);
        if (number == 0.0) {
            number = 0.0;
        }
        const unsigned char *bytes = (const unsigned char *)&number;
        for (size_t index = 0; index < sizeof(double); index++) {
            hash ^= bytes[index];
            hash *= 1099511628211u;
        }
        return hash;
    }
    if (value.tag == PANO_BOOL) {
        hash ^= (size_t)(value.as.b ? 3 : 5);
        hash *= 1099511628211u;
        return hash;
    }
    hash ^= (size_t)11;
    hash *= 1099511628211u;
    return hash;
}

/* The table of the keys of a dictionary and the table of the values of
 * a set are open addressing tables, and the size of a table is always a
 * power of two, so the slot of a key is a mask and not a division.  A
 * division costs more than the rest of the lookup. */
static void pano_index_clear(int *table, int size) {
    for (int index = 0; index < size; index++) {
        table[index] = -1;
    }
}

static void pano_index_insert(int *table, int size, size_t hash,
                              int position) {
    size_t mask = (size_t)size - 1;
    size_t slot = hash & mask;
    while (table[slot] != -1) {
        slot = (slot + 1) & mask;
    }
    table[slot] = position;
}

/* A key of a dictionary is a number, a string, a boolean or null, the
 * same keys the machine accepts.  Any other value is a failure, and the
 * message is the message of the machine. */
static void pano_check_key(PanoValue key) {
    if (key.tag == PANO_INT || key.tag == PANO_FLOAT || key.tag == PANO_STR ||
        key.tag == PANO_BOOL || key.tag == PANO_NULL) {
        return;
    }
    pano_throw("dict keys must be strings, numbers, or null");
}

/* The table of the keys is built again when a key is removed, because
 * the removal moves the keys of the dictionary and the table holds the
 * places of the keys. */
static void pano_dict_reindex(PanoObj *dict) {
    pano_index_clear(dict->index, dict->index_size);
    for (size_t position = 0; position < dict->count; position++) {
        pano_index_insert(dict->index, dict->index_size,
                         pano_hash_value(dict->keys[position]),
                         (int)position);
    }
}

static void pano_dict_rehash(PanoObj *dict, int size) {
    dict->index = (int *)pano_alloc(sizeof(int) * size);
    dict->index_size = size;
    pano_dict_reindex(dict);
}

static int pano_dict_find(PanoObj *dict, PanoValue key) {
    if (dict->count == 0) {
        return -1;
    }
    size_t mask = (size_t)dict->index_size - 1;
    size_t slot = pano_hash_value(key) & mask;
    while (dict->index[slot] != -1) {
        int position = dict->index[slot];
        if (pano_values_equal(dict->keys[position], key)) {
            return position;
        }
        slot = (slot + 1) & mask;
    }
    return -1;
}

static void pano_dict_set(PanoObj *dict, PanoValue key, PanoValue value) {
    pano_check_key(key);
    int position = pano_dict_find(dict, key);
    if (position >= 0) {
        dict->values[position] = value;
        return;
    }
    if (dict->count == dict->cap) {
        dict->cap = dict->cap * 2;
        PanoValue *keys = (PanoValue *)pano_alloc(sizeof(PanoValue) * dict->cap);
        PanoValue *values =
            (PanoValue *)pano_alloc(sizeof(PanoValue) * dict->cap);
        memcpy(keys, dict->keys, sizeof(PanoValue) * dict->count);
        memcpy(values, dict->values, sizeof(PanoValue) * dict->count);
        dict->keys = keys;
        dict->values = values;
    }
    dict->keys[dict->count] = key;
    dict->values[dict->count] = value;
    dict->count++;
    if (dict->count * 2 >= dict->index_size) {
        pano_dict_rehash(dict, dict->index_size * 2);
    } else {
        pano_index_insert(dict->index, dict->index_size,
                         pano_hash_value(key), (int)dict->count - 1);
    }
}

static PanoValue pano_dict_get(PanoObj *dict, PanoValue key) {
    pano_check_key(key);
    int position = pano_dict_find(dict, key);
    if (position < 0) {
        return pano_null_value();
    }
    return dict->values[position];
}

static int pano_dict_has(PanoObj *dict, PanoValue key) {
    pano_check_key(key);
    return pano_dict_find(dict, key) >= 0;
}

/* The value of a key that a name holds.  The name is a text of the
   program, and the hash of a text is the hash of its bytes, so the
   lookup of the name in the table of the keys is a hash and a probe. */
static PanoValue pano_dict_get_c(PanoObj *dict, const char *name) {
    if (dict->count == 0) {
        return pano_null_value();
    }
    size_t mask = (size_t)dict->index_size - 1;
    size_t slot = pano_hash_name(name) & mask;
    while (dict->index[slot] != -1) {
        int position = dict->index[slot];
        PanoValue key = dict->keys[position];
        if (key.tag == PANO_STR && strcmp(key.as.obj->data, name) == 0) {
            return dict->values[position];
        }
        slot = (slot + 1) & mask;
    }
    return pano_null_value();
}

/* The method of a `with` target.  The target is a dictionary that holds
   the method, like the machine: a target that does not hold the method
   is a failure, and a method that is not a function is a failure too. */
static PanoValue pano_protocol_get(PanoValue target, const char *name) {
    PanoValue method = pano_null_value();
    if (target.tag == PANO_DICT) {
        method = pano_dict_get_c(target.as.obj, name);
    }
    if (method.tag == PANO_NULL) {
        pano_throw("'with' target does not implement '%s'", name);
    }
    if (method.tag != PANO_FUNC && method.tag != PANO_BUILTIN) {
        pano_throw("'with' target method '%s' is not callable", name);
    }
    return method;
}

static void pano_dict_remove(PanoObj *dict, PanoValue key) {
    pano_check_key(key);
    int position = pano_dict_find(dict, key);
    if (position < 0) {
        pano_throw("key not found");
    }
    for (size_t index = (size_t)position; index + 1 < dict->count; index++) {
        dict->keys[index] = dict->keys[index + 1];
        dict->values[index] = dict->values[index + 1];
    }
    dict->count--;
    pano_dict_reindex(dict);
}

/* ------------------------------------------------------------------ */
/* The sets                                                             */
/* ------------------------------------------------------------------ */

/* A set holds the values that are not equal to each other, and it keeps
 * the order the values came in, so a set prints its values the way they
 * were added.  The values of a set are the values a dictionary accepts as
 * a key: a number, a string, a boolean or null. */
static PanoValue pano_set_new(void) {
    PanoObj *object = pano_new_obj(PANO_SET);
    object->cap = 8;
    object->items = (PanoValue *)pano_alloc(sizeof(PanoValue) * object->cap);
    object->index_size = 16;
    object->index = (int *)pano_alloc(sizeof(int) * object->index_size);
    for (int index = 0; index < object->index_size; index++) {
        object->index[index] = -1;
    }
    return pano_obj_value(object);
}

/* The table of the values of a set is built again when a value is
 * removed, because the removal moves the values of the set and the table
 * holds the places of the values. */
static void pano_set_reindex(PanoObj *set) {
    pano_index_clear(set->index, set->index_size);
    for (size_t position = 0; position < set->count; position++) {
        pano_index_insert(set->index, set->index_size,
                         pano_hash_value(set->items[position]),
                         (int)position);
    }
}

static void pano_set_rehash(PanoObj *set, int size) {
    set->index = (int *)pano_alloc(sizeof(int) * size);
    set->index_size = size;
    pano_set_reindex(set);
}

static int pano_set_find(PanoObj *set, PanoValue item) {
    if (set->count == 0) {
        return -1;
    }
    size_t mask = (size_t)set->index_size - 1;
    size_t slot = pano_hash_value(item) & mask;
    while (set->index[slot] != -1) {
        int position = set->index[slot];
        if (pano_values_equal(set->items[position], item)) {
            return position;
        }
        slot = (slot + 1) & mask;
    }
    return -1;
}

static void pano_set_add(PanoObj *set, PanoValue item) {
    pano_check_key(item);
    int position = pano_set_find(set, item);
    if (position >= 0) {
        /* A value that is already in the set keeps its place and takes the
           new value, the way the machine does. */
        set->items[position] = item;
        return;
    }
    if (set->count == set->cap) {
        set->cap = set->cap * 2;
        PanoValue *items = (PanoValue *)pano_alloc(sizeof(PanoValue) * set->cap);
        memcpy(items, set->items, sizeof(PanoValue) * set->count);
        set->items = items;
    }
    set->items[set->count] = item;
    set->count++;
    if (set->count * 2 >= set->index_size) {
        pano_set_rehash(set, set->index_size * 2);
    } else {
        pano_index_insert(set->index, set->index_size,
                         pano_hash_value(item), (int)set->count - 1);
    }
}

static void pano_set_remove(PanoObj *set, PanoValue item) {
    pano_check_key(item);
    int position = pano_set_find(set, item);
    if (position < 0) {
        pano_throw("value not in set");
    }
    for (size_t index = (size_t)position; index + 1 < set->count; index++) {
        set->items[index] = set->items[index + 1];
    }
    set->count--;
    pano_set_reindex(set);
}

static PanoValue pano_set_values(PanoObj *set) {
    PanoValue list = pano_list_new();
    pano_list_reserve(list.as.obj, set->count);
    for (size_t index = 0; index < set->count; index++) {
        pano_list_push(list.as.obj, set->items[index]);
    }
    return list;
}

static PanoValue pano_set_union(PanoObj *left, PanoObj *right) {
    PanoValue result = pano_set_new();
    for (size_t index = 0; index < left->count; index++) {
        pano_set_add(result.as.obj, left->items[index]);
    }
    for (size_t index = 0; index < right->count; index++) {
        pano_set_add(result.as.obj, right->items[index]);
    }
    return result;
}

static PanoValue pano_set_intersection(PanoObj *left, PanoObj *right) {
    PanoValue result = pano_set_new();
    for (size_t index = 0; index < left->count; index++) {
        if (pano_set_find(right, left->items[index]) >= 0) {
            pano_set_add(result.as.obj, left->items[index]);
        }
    }
    return result;
}

static PanoValue pano_set_difference(PanoObj *left, PanoObj *right) {
    PanoValue result = pano_set_new();
    for (size_t index = 0; index < left->count; index++) {
        if (pano_set_find(right, left->items[index]) < 0) {
            pano_set_add(result.as.obj, left->items[index]);
        }
    }
    return result;
}

static PanoValue pano_builtin_set(PanoValue *args, int count) {
    if (count > 1) {
        pano_throw("set() expects 0 or 1 arguments, got %d", count);
    }
    PanoValue result = pano_set_new();
    if (count == 0) {
        return result;
    }
    if (args[0].tag != PANO_LIST) {
        pano_throw("set() expects a list");
    }
    PanoObj *list = args[0].as.obj;
    for (size_t index = 0; index < list->count; index++) {
        pano_set_add(result.as.obj, list->items[index]);
    }
    return result;
}

/* ------------------------------------------------------------------ */
/* The secrets                                                         */
/* ------------------------------------------------------------------ */

/* A secret is a value that is masked in every rendering.  The value it
   holds is only reachable through the method `reveal`, which keeps the
   way out of the secret easy to find. */
#define PANO_SECRET_MASK "***"

static PanoValue pano_secret_new(PanoValue value) {
    PanoObj *object = pano_new_obj(PANO_SECRET);
    object->secret = value;
    return pano_obj_value(object);
}

static PanoValue pano_builtin_secret(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("secret() expects 1 argument, got %d", count);
    }
    return pano_secret_new(args[0]);
}

/* The `del` statement removes an item from a dict or from a list.  The
   failures are the failures of the machine, word for word. */
static void pano_delete_index(PanoValue obj, PanoValue index) {
    if (obj.tag == PANO_DICT) {
        pano_dict_remove(obj.as.obj, index);
        return;
    }
    if (obj.tag != PANO_LIST) {
        pano_throw("can only delete from a list or a dict");
    }
    if (index.tag != PANO_INT) {
        pano_throw("list index must be an integer");
    }
    PanoObj *list = obj.as.obj;
    int64_t position = index.as.i;
    if (position < 0 || position >= (int64_t)list->count) {
        pano_throw("list index %lld out of range", (long long)position);
    }
    for (size_t at = (size_t)position; at + 1 < list->count; at++) {
        list->items[at] = list->items[at + 1];
    }
    list->count--;
}

/* ------------------------------------------------------------------ */
/* The truth, the equality and the printing                            */
/* ------------------------------------------------------------------ */

static int pano_truthy(PanoValue value) {
    switch (value.tag) {
    case PANO_NULL:
        return 0;
    case PANO_BOOL:
        return value.as.b ? 1 : 0;
    case PANO_INT:
        return value.as.i != 0;
    case PANO_FLOAT:
        return value.as.f != 0.0;
    case PANO_STR:
        return value.as.obj->len != 0;
    case PANO_LIST:
        return value.as.obj->count != 0;
    case PANO_BYTES:
        return value.as.obj->len != 0;
    case PANO_ERROR:
        return 1;
    default:
        return 1;
    }
}

static int pano_is_number(PanoValue value) {
    return value.tag == PANO_INT || value.tag == PANO_FLOAT;
}

static double pano_as_double(PanoValue value) {
    if (value.tag == PANO_INT) {
        return (double)value.as.i;
    }
    return value.as.f;
}

static int pano_values_equal_slow(PanoValue left, PanoValue right);

/* The equality has a fast path for the two whole numbers and for the
   two empty values, and the fast path is inlined into the program. */
static inline int pano_values_equal(PanoValue left, PanoValue right) {
    if (left.tag == PANO_INT && right.tag == PANO_INT) {
        return left.as.i == right.as.i;
    }
    if (left.tag == PANO_NULL || right.tag == PANO_NULL) {
        return left.tag == PANO_NULL && right.tag == PANO_NULL;
    }
    return pano_values_equal_slow(left, right);
}

static int pano_values_equal_slow(PanoValue left, PanoValue right) {
    if (left.tag == PANO_SECRET || right.tag == PANO_SECRET) {
        /* Two secrets are the same secret when the values they hold are
           the same value, and a secret is never the same value as
           something that is not a secret. */
        if (left.tag != PANO_SECRET || right.tag != PANO_SECRET) {
            return 0;
        }
        return pano_values_equal(left.as.obj->secret, right.as.obj->secret);
    }
    if (left.tag == PANO_BOOL || right.tag == PANO_BOOL) {
        if (left.tag != PANO_BOOL || right.tag != PANO_BOOL) {
            return 0;
        }
        return left.as.b == right.as.b;
    }
    if (left.tag == PANO_NULL || right.tag == PANO_NULL) {
        return left.tag == PANO_NULL && right.tag == PANO_NULL;
    }
    if (pano_is_number(left) && pano_is_number(right)) {
        if (left.tag == PANO_INT && right.tag == PANO_INT) {
            return left.as.i == right.as.i;
        }
        return pano_as_double(left) == pano_as_double(right);
    }
    if (left.tag == PANO_STR && right.tag == PANO_STR) {
        PanoObj *a = left.as.obj;
        PanoObj *b = right.as.obj;
        return a->len == b->len && memcmp(a->data, b->data, a->len) == 0;
    }
    if (left.tag == PANO_BYTES || right.tag == PANO_BYTES) {
        if (left.tag != PANO_BYTES || right.tag != PANO_BYTES) {
            return 0;
        }
        PanoObj *a = left.as.obj;
        PanoObj *b = right.as.obj;
        return a->len == b->len &&
               (a->len == 0 || memcmp(a->data, b->data, a->len) == 0);
    }
    if (left.tag == PANO_ERROR || right.tag == PANO_ERROR) {
        if (left.tag != PANO_ERROR || right.tag != PANO_ERROR) {
            return 0;
        }
        PanoObj *a = left.as.obj;
        PanoObj *b = right.as.obj;
        return pano_values_equal(a->err_code, b->err_code) &&
               pano_values_equal(a->err_msg, b->err_msg);
    }
    if (left.tag == PANO_LIST && right.tag == PANO_LIST) {
        PanoObj *a = left.as.obj;
        PanoObj *b = right.as.obj;
        if (a->count != b->count) {
            return 0;
        }
        for (size_t index = 0; index < a->count; index++) {
            if (!pano_values_equal(a->items[index], b->items[index])) {
                return 0;
            }
        }
        return 1;
    }
    if (left.tag == PANO_DICT && right.tag == PANO_DICT) {
        PanoObj *a = left.as.obj;
        PanoObj *b = right.as.obj;
        if (a->count != b->count) {
            return 0;
        }
        for (size_t index = 0; index < a->count; index++) {
            if (!pano_dict_has(b, a->keys[index])) {
                return 0;
            }
            if (!pano_values_equal(a->values[index],
                                  pano_dict_get(b, a->keys[index]))) {
                return 0;
            }
        }
        return 1;
    }
    if (left.tag == PANO_SET && right.tag == PANO_SET) {
        PanoObj *a = left.as.obj;
        PanoObj *b = right.as.obj;
        if (a->count != b->count) {
            return 0;
        }
        for (size_t index = 0; index < a->count; index++) {
            if (pano_set_find(b, a->items[index]) < 0) {
                return 0;
            }
        }
        return 1;
    }
    if (left.tag == PANO_STRUCT || right.tag == PANO_STRUCT) {
        if (left.tag != PANO_STRUCT || right.tag != PANO_STRUCT) {
            return 0;
        }
        PanoObj *a = left.as.obj;
        PanoObj *b = right.as.obj;
        if (strcmp(a->name, b->name) != 0 || a->count != b->count) {
            return 0;
        }
        for (size_t index = 0; index < a->count; index++) {
            if (strcmp(a->field_names[index], b->field_names[index]) != 0) {
                return 0;
            }
            if (!pano_values_equal(a->field_values[index],
                                  b->field_values[index])) {
                return 0;
            }
        }
        return 1;
    }
    return 0;
}

/* The text of a float, the way Python prints it: the shortest text that
 * reads back to the same float. */
static void pano_format_float(char *out, size_t size, double number) {
    /* The format of a float is the one of the runtime: the shortest text
       that reads back to the same number, the exponential form only when
       the exponent is small or large, and the ".0" of a whole number. */
    if (number != number) {
        snprintf(out, size, "nan");
        return;
    }
    if (number > 1.7976931348623157e308) {
        snprintf(out, size, "inf");
        return;
    }
    if (number < -1.7976931348623157e308) {
        snprintf(out, size, "-inf");
        return;
    }

    char buffer[64];
    int digits = 17;
    for (int precision = 1; precision <= 17; precision++) {
        snprintf(buffer, sizeof(buffer), "%.*e", precision - 1, number);
        if (strtod(buffer, NULL) == number) {
            digits = precision;
            break;
        }
    }

    const char *marker = strchr(buffer, 'e');
    int exponent = marker ? atoi(marker + 1) : 0;

    if (exponent < -4 || exponent >= 16) {
        /* The exponential form: 1e+16, 1.5e+20, 1e-05. */
        char mantissa[64];
        size_t length = 0;
        for (const char *at = buffer; *at && *at != 'e'; at++) {
            mantissa[length++] = *at;
        }
        mantissa[length] = '\0';
        if (strchr(mantissa, '.')) {
            while (length > 0 && mantissa[length - 1] == '0') {
                length--;
            }
            if (length > 0 && mantissa[length - 1] == '.') {
                length--;
            }
            mantissa[length] = '\0';
        }
        snprintf(out, size, "%se%s%02d", mantissa, exponent < 0 ? "-" : "+",
                 exponent < 0 ? -exponent : exponent);
        return;
    }

    int decimals = digits - 1 - exponent;
    if (decimals < 0) {
        decimals = 0;
    }
    snprintf(out, size, "%.*f", decimals, number);
    if (!strpbrk(out, ".eEn")) {
        size_t length = strlen(out);
        if (length + 3 < size) {
            out[length] = '.';
            out[length + 1] = '0';
            out[length + 2] = '\0';
        }
    }
}

/* The text of a value, the way the runtime prints it. */
static char *pano_stringify(PanoValue value) {
    switch (value.tag) {
    case PANO_NULL:
        return "null";
    case PANO_BOOL:
        return value.as.b ? "true" : "false";
    case PANO_INT: {
        char *out = (char *)pano_alloc(64);
        snprintf(out, 64, "%lld", (long long)value.as.i);
        return out;
    }
    case PANO_FLOAT: {
        char *out = (char *)pano_alloc(64);
        pano_format_float(out, 64, value.as.f);
        return out;
    }
    case PANO_STR:
        return value.as.obj->data;
    case PANO_SECRET:
        return PANO_SECRET_MASK;
    case PANO_BYTES:
        return pano_format_bytes(value.as.obj, "bytes[");
    case PANO_ERROR: {
        PanoObj *code = value.as.obj->err_code.as.obj;
        size_t size = 7 + code->len + 1;
        char *out = (char *)pano_alloc(size);
        memcpy(out, "error(", 6);
        if (code->len) {
            memcpy(out + 6, code->data, code->len);
        }
        out[6 + code->len] = ')';
        out[7 + code->len] = '\0';
        return out;
    }
    case PANO_LIST: {
        PanoObj *list = value.as.obj;
        size_t size = 2;
        for (size_t index = 0; index < list->count; index++) {
            size += strlen(pano_stringify(list->items[index])) + 2;
        }
        char *out = (char *)pano_alloc(size);
        size_t at = 0;
        out[at++] = '[';
        for (size_t index = 0; index < list->count; index++) {
            if (index) {
                out[at++] = ',';
                out[at++] = ' ';
            }
            const char *text = pano_stringify(list->items[index]);
            size_t len = strlen(text);
            memcpy(out + at, text, len);
            at += len;
        }
        out[at++] = ']';
        out[at] = '\0';
        return out;
    }
    case PANO_DICT: {
        PanoObj *dict = value.as.obj;
        size_t size = 2;
        for (size_t index = 0; index < dict->count; index++) {
            size += strlen(pano_stringify(dict->keys[index])) +
                    strlen(pano_stringify(dict->values[index])) + 4;
        }
        char *out = (char *)pano_alloc(size);
        size_t at = 0;
        out[at++] = '{';
        for (size_t index = 0; index < dict->count; index++) {
            if (index) {
                out[at++] = ',';
                out[at++] = ' ';
            }
            const char *key = pano_stringify(dict->keys[index]);
            size_t len = strlen(key);
            memcpy(out + at, key, len);
            at += len;
            out[at++] = ':';
            out[at++] = ' ';
            const char *item = pano_stringify(dict->values[index]);
            len = strlen(item);
            memcpy(out + at, item, len);
            at += len;
        }
        out[at++] = '}';
        out[at] = '\0';
        return out;
    }
    case PANO_SET: {
        PanoObj *set = value.as.obj;
        size_t size = 2;
        for (size_t index = 0; index < set->count; index++) {
            size += strlen(pano_stringify(set->items[index])) + 2;
        }
        char *out = (char *)pano_alloc(size);
        size_t at = 0;
        out[at++] = '{';
        for (size_t index = 0; index < set->count; index++) {
            if (index) {
                out[at++] = ',';
                out[at++] = ' ';
            }
            const char *item = pano_stringify(set->items[index]);
            size_t len = strlen(item);
            memcpy(out + at, item, len);
            at += len;
        }
        out[at++] = '}';
        out[at] = '\0';
        return out;
    }
    case PANO_FUNC: {
        char *out = (char *)pano_alloc(64);
        snprintf(out, 64, "<fn %s>", value.as.obj->name);
        return out;
    }
    case PANO_BUILTIN: {
        char *out = (char *)pano_alloc(64);
        snprintf(out, 64, "<builtin %s>", value.as.obj->name);
        return out;
    }
    case PANO_STRUCT: {
        PanoObj *object = value.as.obj;
        size_t size = strlen(object->name) + 3;
        for (size_t index = 0; index < object->count; index++) {
            size += strlen(object->field_names[index]) +
                    strlen(pano_stringify(object->field_values[index])) + 4;
        }
        char *out = (char *)pano_alloc(size);
        size_t at = 0;
        size_t len = strlen(object->name);
        memcpy(out + at, object->name, len);
        at += len;
        out[at++] = '{';
        for (size_t index = 0; index < object->count; index++) {
            if (index) {
                out[at++] = ',';
                out[at++] = ' ';
            }
            len = strlen(object->field_names[index]);
            memcpy(out + at, object->field_names[index], len);
            at += len;
            out[at++] = ':';
            out[at++] = ' ';
            const char *item = pano_stringify(object->field_values[index]);
            len = strlen(item);
            memcpy(out + at, item, len);
            at += len;
        }
        out[at++] = '}';
        out[at] = '\0';
        return out;
    }
    }
    return "null";
}

/* The text of a value, the way the `!r` conversion prints it. */
static char *pano_repr(PanoValue value) {
    if (value.tag == PANO_SECRET) {
        return PANO_SECRET_MASK;
    }
    if (value.tag == PANO_BYTES) {
        return pano_format_bytes(value.as.obj, "bytes[");
    }
    if (value.tag == PANO_ERROR) {
        PanoObj *code = value.as.obj->err_code.as.obj;
        const char *msg_repr = pano_repr(value.as.obj->err_msg);
        size_t msg_len = strlen(msg_repr);
        size_t size = 6 + code->len + 2 + msg_len + 2;
        char *out = (char *)pano_alloc(size);
        size_t at = 0;
        memcpy(out + at, "error(", 6);
        at += 6;
        if (code->len) {
            memcpy(out + at, code->data, code->len);
            at += code->len;
        }
        out[at++] = ',';
        out[at++] = ' ';
        memcpy(out + at, msg_repr, msg_len);
        at += msg_len;
        out[at++] = ')';
        out[at] = '\0';
        return out;
    }
    if (value.tag == PANO_STR) {
        PanoObj *text = value.as.obj;
        size_t size = text->len * 2 + 3;
        char *out = (char *)pano_alloc(size);
        size_t at = 0;
        out[at++] = '"';
        for (size_t index = 0; index < text->len; index++) {
            char char_ = text->data[index];
            if (char_ == '"' || char_ == '\\') {
                out[at++] = '\\';
                out[at++] = char_;
            } else if (char_ == '\n') {
                out[at++] = '\\';
                out[at++] = 'n';
            } else if (char_ == '\t') {
                out[at++] = '\\';
                out[at++] = 't';
            } else if (char_ == '\r') {
                out[at++] = '\\';
                out[at++] = 'r';
            } else {
                out[at++] = char_;
            }
        }
        out[at++] = '"';
        out[at] = '\0';
        return out;
    }
    if (value.tag == PANO_LIST) {
        PanoObj *list = value.as.obj;
        size_t size = 2;
        for (size_t index = 0; index < list->count; index++) {
            size += strlen(pano_repr(list->items[index])) + 2;
        }
        char *out = (char *)pano_alloc(size);
        size_t at = 0;
        out[at++] = '[';
        for (size_t index = 0; index < list->count; index++) {
            if (index) {
                out[at++] = ',';
                out[at++] = ' ';
            }
            const char *text = pano_repr(list->items[index]);
            size_t len = strlen(text);
            memcpy(out + at, text, len);
            at += len;
        }
        out[at++] = ']';
        out[at] = '\0';
        return out;
    }
    if (value.tag == PANO_DICT) {
        PanoObj *dict = value.as.obj;
        size_t size = 2;
        for (size_t index = 0; index < dict->count; index++) {
            size += strlen(pano_repr(dict->keys[index])) +
                    strlen(pano_repr(dict->values[index])) + 4;
        }
        char *out = (char *)pano_alloc(size);
        size_t at = 0;
        out[at++] = '{';
        for (size_t index = 0; index < dict->count; index++) {
            if (index) {
                out[at++] = ',';
                out[at++] = ' ';
            }
            const char *key = pano_repr(dict->keys[index]);
            size_t len = strlen(key);
            memcpy(out + at, key, len);
            at += len;
            out[at++] = ':';
            out[at++] = ' ';
            const char *item = pano_repr(dict->values[index]);
            len = strlen(item);
            memcpy(out + at, item, len);
            at += len;
        }
        out[at++] = '}';
        out[at] = '\0';
        return out;
    }
    if (value.tag == PANO_SET) {
        PanoObj *set = value.as.obj;
        size_t size = 2;
        for (size_t index = 0; index < set->count; index++) {
            size += strlen(pano_repr(set->items[index])) + 2;
        }
        char *out = (char *)pano_alloc(size);
        size_t at = 0;
        out[at++] = '{';
        for (size_t index = 0; index < set->count; index++) {
            if (index) {
                out[at++] = ',';
                out[at++] = ' ';
            }
            const char *item = pano_repr(set->items[index]);
            size_t len = strlen(item);
            memcpy(out + at, item, len);
            at += len;
        }
        out[at++] = '}';
        out[at] = '\0';
        return out;
    }
    if (value.tag == PANO_STRUCT) {
        PanoObj *object = value.as.obj;
        size_t size = strlen(object->name) + 3;
        for (size_t index = 0; index < object->count; index++) {
            size += strlen(object->field_names[index]) +
                    strlen(pano_repr(object->field_values[index])) + 4;
        }
        char *out = (char *)pano_alloc(size);
        size_t at = 0;
        size_t len = strlen(object->name);
        memcpy(out + at, object->name, len);
        at += len;
        out[at++] = '{';
        for (size_t index = 0; index < object->count; index++) {
            if (index) {
                out[at++] = ',';
                out[at++] = ' ';
            }
            len = strlen(object->field_names[index]);
            memcpy(out + at, object->field_names[index], len);
            at += len;
            out[at++] = ':';
            out[at++] = ' ';
            const char *item = pano_repr(object->field_values[index]);
            len = strlen(item);
            memcpy(out + at, item, len);
            at += len;
        }
        out[at++] = '}';
        out[at] = '\0';
        return out;
    }
    return pano_stringify(value);
}

/* The name of a type in a message of an error.  A list is a list, and a
   function is a function. */
static const char *pano_type_name(PanoValue value) {
    switch (value.tag) {
    case PANO_NULL:
        return "null";
    case PANO_BOOL:
        return "bool";
    case PANO_INT:
        return "int";
    case PANO_FLOAT:
        return "float";
    case PANO_STR:
        return "string";
    case PANO_LIST:
        return "list";
    case PANO_DICT:
        return "dict";
    case PANO_SET:
        return "set";
    case PANO_FUNC:
        return "function";
    case PANO_BUILTIN:
        return "builtin";
    case PANO_SECRET:
        return "secret";
    case PANO_BYTES:
        return "bytes";
    case PANO_ERROR:
        return "error";
    case PANO_STRUCT:
        return value.as.obj->name;
    }
    return "value";
}

/* The name of a type in the answer of the builtin 'type_of'.  The
   machine names a list an array and a function a fn, and the backend
   names them the same way, so that a program prints the same under both.
   A builtin of the language is a function of the machine and not a
   function of the program, and the machine has no name for it. */
static const char *pano_public_type_name(PanoValue value) {
    switch (value.tag) {
    case PANO_NULL:
        return "null";
    case PANO_BOOL:
        return "bool";
    case PANO_INT:
        return "int";
    case PANO_FLOAT:
        return "float";
    case PANO_STR:
        return "string";
    case PANO_LIST:
        return "array";
    case PANO_DICT:
        return "dict";
    case PANO_SET:
        return "set";
    case PANO_FUNC:
        return "fn";
    case PANO_BUILTIN:
        return "any";
    case PANO_SECRET:
        return "secret";
    case PANO_BYTES:
        return "bytes";
    case PANO_ERROR:
        return "error";
    case PANO_STRUCT:
        return "any";
    }
    return "any";
}

/* ------------------------------------------------------------------ */
/* The canonical dump                                                  */
/* ------------------------------------------------------------------ */

/* The text of a dump grows while it is built, and the arena of the
   runtime never gives a block back, so the buffer grows by copying. */
typedef struct PanoText {
    char *data;
    size_t len;
    size_t cap;
} PanoText;

static void pano_text_add(PanoText *text, const char *piece) {
    size_t len = strlen(piece);
    if (text->len + len + 1 > text->cap) {
        size_t cap = text->cap ? text->cap * 2 : 128;
        while (cap < text->len + len + 1) {
            cap *= 2;
        }
        char *data = (char *)pano_alloc(cap);
        if (text->data) {
            memcpy(data, text->data, text->len);
        }
        text->data = data;
        text->cap = cap;
    }
    memcpy(text->data + text->len, piece, len);
    text->len += len;
    text->data[text->len] = '\0';
}

static void pano_text_add_char(PanoText *text, char piece) {
    char buffer[2];
    buffer[0] = piece;
    buffer[1] = '\0';
    pano_text_add(text, buffer);
}

/* A pair of a dictionary, the text of its key and the text of its
   value.  The pairs of a dictionary are sorted by the text of the key,
   and the machine sorts them the same way. */
typedef struct PanoPair {
    const char *key;
    const char *value;
} PanoPair;

static int pano_pair_compare(const void *left, const void *right) {
    const PanoPair *a = (const PanoPair *)left;
    const PanoPair *b = (const PanoPair *)right;
    int order = strcmp(a->key, b->key);
    if (order != 0) {
        return order;
    }
    return strcmp(a->value, b->value);
}

static void pano_dump_into(PanoText *text, PanoValue value);

static char *pano_canonical_dump(PanoValue value) {
    PanoText text;
    text.data = NULL;
    text.len = 0;
    text.cap = 0;
    pano_dump_into(&text, value);
    return text.data;
}

static void pano_dump_into(PanoText *text, PanoValue value) {
    switch (value.tag) {
    case PANO_NULL:
        pano_text_add(text, "null");
        return;
    case PANO_BOOL:
        pano_text_add(text, value.as.b ? "true" : "false");
        return;
    case PANO_INT: {
        char buffer[32];
        snprintf(buffer, sizeof(buffer), "%lld", (long long)value.as.i);
        pano_text_add(text, buffer);
        return;
    }
    case PANO_FLOAT: {
        char buffer[64];
        pano_format_float(buffer, sizeof(buffer), value.as.f);
        pano_text_add(text, buffer);
        return;
    }
    case PANO_STR:
        pano_text_add(text, pano_repr(value));
        return;
    case PANO_SECRET:
        pano_text_add(text, "\"" PANO_SECRET_MASK "\"");
        return;
    case PANO_BYTES:
        pano_text_add(text, pano_format_bytes(value.as.obj, "["));
        return;
    case PANO_ERROR:
        pano_text_add(text, "{\"code\": ");
        pano_text_add(text, pano_repr(value.as.obj->err_code));
        pano_text_add_char(text, '}');
        return;
    case PANO_LIST: {
        PanoObj *list = value.as.obj;
        pano_text_add_char(text, '[');
        for (size_t index = 0; index < list->count; index++) {
            if (index) {
                pano_text_add(text, ", ");
            }
            pano_dump_into(text, list->items[index]);
        }
        pano_text_add_char(text, ']');
        return;
    }
    case PANO_SET: {
        PanoObj *set = value.as.obj;
        pano_text_add_char(text, '[');
        for (size_t index = 0; index < set->count; index++) {
            if (index) {
                pano_text_add(text, ", ");
            }
            pano_dump_into(text, set->items[index]);
        }
        pano_text_add_char(text, ']');
        return;
    }
    case PANO_DICT: {
        PanoObj *dict = value.as.obj;
        size_t count = dict->count;
        PanoPair *pairs = NULL;
        if (count) {
            pairs = (PanoPair *)pano_alloc(sizeof(PanoPair) * count);
        }
        for (size_t index = 0; index < count; index++) {
            pairs[index].key = pano_canonical_dump(dict->keys[index]);
            pairs[index].value = pano_canonical_dump(dict->values[index]);
        }
        if (count > 1) {
            qsort(pairs, count, sizeof(PanoPair), pano_pair_compare);
        }
        pano_text_add_char(text, '{');
        for (size_t index = 0; index < count; index++) {
            if (index) {
                pano_text_add(text, ", ");
            }
            pano_text_add(text, pairs[index].key);
            pano_text_add(text, ": ");
            pano_text_add(text, pairs[index].value);
        }
        pano_text_add_char(text, '}');
        return;
    }
    case PANO_FUNC:
        pano_throw("cannot canonicalize PanoFunction");
        return;
    case PANO_BUILTIN:
        pano_throw("cannot canonicalize Builtin");
        return;
    }
    pano_throw("cannot canonicalize value");
}

static PanoValue pano_builtin_dump(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("dump() expects 1 argument, got %d", count);
    }
    return pano_str_from_c(pano_canonical_dump(args[0]));
}

static PanoValue pano_builtin_Ok(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("Ok() expects 1 argument");
    }
    PanoValue result = pano_dict_new();
    pano_dict_set(result.as.obj, pano_str_from_c("ok"), args[0]);
    return result;
}

static PanoValue pano_builtin_Err(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("Err() expects 1 argument");
    }
    PanoValue result = pano_dict_new();
    pano_dict_set(result.as.obj, pano_str_from_c("err"), args[0]);
    return result;
}

static PanoValue pano_builtin_is_ok(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("is_ok() expects 1 argument");
    }
    if (args[0].tag != PANO_DICT) {
        return pano_bool_value(0);
    }
    return pano_bool_value(pano_dict_has(args[0].as.obj, pano_str_from_c("ok")));
}

static PanoValue pano_builtin_is_err(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("is_err() expects 1 argument");
    }
    if (args[0].tag != PANO_DICT) {
        return pano_bool_value(0);
    }
    PanoObj *dict = args[0].as.obj;
    return pano_bool_value(pano_dict_has(dict, pano_str_from_c("err"))
                         && !pano_dict_has(dict, pano_str_from_c("ok")));
}

/* The builtins of an option: `some(v)` is an option that carries a
   value, `none()` is an option that carries nothing, and the two `is_`
   builtins report which one it is without taking the value apart. */
static PanoValue pano_builtin_some(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("some() expects 1 argument");
    }
    PanoValue option = pano_dict_new();
    pano_dict_set(option.as.obj, pano_str_from_c("some"), args[0]);
    return option;
}

static PanoValue pano_builtin_none(PanoValue *args, int count) {
    if (count != 0) {
        pano_throw("none() expects no argument");
    }
    (void)args;
    PanoValue option = pano_dict_new();
    pano_dict_set(option.as.obj, pano_str_from_c("none"), pano_null_value());
    return option;
}

static PanoValue pano_builtin_is_some(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("is_some() expects 1 argument");
    }
    if (args[0].tag != PANO_DICT) {
        return pano_bool_value(0);
    }
    return pano_bool_value(pano_dict_has(args[0].as.obj, pano_str_from_c("some")));
}

static PanoValue pano_builtin_is_none(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("is_none() expects 1 argument");
    }
    if (args[0].tag != PANO_DICT) {
        return pano_bool_value(0);
    }
    return pano_bool_value(pano_dict_has(args[0].as.obj, pano_str_from_c("none")));
}

/* Take the payload of a Result or of an option, or hand it back.
   A Result is a dict with an `ok` key or an `err` key, and an option is
   a dict with a `some` key or a `none` key.  The payload key wins when
   the dict has one, so `Ok` wins over `Err` and `some` wins over `none`.
   A value that is neither is an error.  The return is 1 when `out` holds
   the unwrapped value, and 0 when the caller has to return the value
   itself, so a `?` on a value that carries nothing gives it back to the
   caller. */
static int pano_unwrap_result(PanoValue value, PanoValue *out) {
    if (value.tag != PANO_DICT) {
        pano_throw("'?' expects a Result or an option value, got %s", pano_public_type_name(value));
    }
    if (pano_dict_has(value.as.obj, pano_str_from_c("ok"))) {
        *out = pano_dict_get_c(value.as.obj, "ok");
        return 1;
    }
    if (pano_dict_has(value.as.obj, pano_str_from_c("some"))) {
        *out = pano_dict_get_c(value.as.obj, "some");
        return 1;
    }
    if (pano_dict_has(value.as.obj, pano_str_from_c("err"))) {
        return 0;
    }
    if (pano_dict_has(value.as.obj, pano_str_from_c("none"))) {
        return 0;
    }
    pano_throw("'?' expects a Result or an option value");
    return 0;
}

/* ------------------------------------------------------------------ */
/* The arithmetic                                                      */
/* ------------------------------------------------------------------ */

/* The integers of the language are 64 bits wide, in every engine.  An
 * operation that leaves the range is an error and not a number that
 * wraps around, so that a program behaves the same under the machine
 * and under the backend. */
#define PANO_INT_MIN (-9223372036854775807LL - 1)
#define PANO_INT_MAX 9223372036854775807LL

static int64_t pano_int_overflow(void) {
    pano_throw("integer overflow");
    return 0;
}

static int64_t pano_add_int(int64_t a, int64_t b) {
    int64_t result;
    if (__builtin_add_overflow(a, b, &result)) {
        return pano_int_overflow();
    }
    return result;
}

static int64_t pano_sub_int(int64_t a, int64_t b) {
    int64_t result;
    if (__builtin_sub_overflow(a, b, &result)) {
        return pano_int_overflow();
    }
    return result;
}

static int64_t pano_mul_int(int64_t a, int64_t b) {
    int64_t result;
    if (__builtin_mul_overflow(a, b, &result)) {
        return pano_int_overflow();
    }
    return result;
}

/* The remainder of the division of two whole numbers, the way the
   machine does it: the rest has the sign of the divisor.  The smallest
   number divided by minus one is zero, and the machine of the system
   cannot compute it. */
static int64_t pano_mod_int(int64_t a, int64_t b) {
    if (a == PANO_INT_MIN && b == -1) {
        return 0;
    }
    int64_t rest = a % b;
    if (rest != 0 && ((rest < 0) != (b < 0))) {
        rest += b;
    }
    return rest;
}

static int64_t pano_shl_int(int64_t a, int64_t b) {
    if (a == 0 || b == 0) {
        return a;
    }
    if (b >= 64) {
        return pano_int_overflow();
    }
    unsigned shift = (unsigned)b;
    if (a > 0) {
        if (b >= 63 || a > (PANO_INT_MAX >> shift)) {
            return pano_int_overflow();
        }
        return (int64_t)((uint64_t)a << shift);
    }
    uint64_t mag = (uint64_t)0 - (uint64_t)a;
    uint64_t max_mag = UINT64_C(1) << (63U - shift);
    if (mag > max_mag) {
        return pano_int_overflow();
    }
    return (int64_t)((uint64_t)a << shift);
}

static int64_t pano_shr_int(int64_t a, int64_t b) {
    if (b >= 63) {
        return a < 0 ? -1 : 0;
    }
    return a >> b;
}

static PanoValue pano_add_slow(PanoValue left, PanoValue right);

/* The arithmetic has a fast path for the two whole numbers, and the
   fast path is inlined into the program.  The slow path holds the
   strings, the lists and the failures, and it stays out of the line. */
static inline PanoValue pano_add(PanoValue left, PanoValue right) {
    if (left.tag == PANO_INT && right.tag == PANO_INT) {
        return pano_int_value(pano_add_int(left.as.i, right.as.i));
    }
    return pano_add_slow(left, right);
}

static PanoValue pano_add_slow(PanoValue left, PanoValue right) {
    if (left.tag == PANO_STR && right.tag == PANO_STR) {
        return pano_str_concat(left, right);
    }
    if (left.tag == PANO_BYTES && right.tag == PANO_BYTES) {
        return pano_bytes_concat(left, right);
    }
    if (left.tag == PANO_LIST && right.tag == PANO_LIST) {
        PanoValue result = pano_list_new();
        PanoObj *a = left.as.obj;
        PanoObj *b = right.as.obj;
        for (size_t index = 0; index < a->count; index++) {
            pano_list_push(result.as.obj, a->items[index]);
        }
        for (size_t index = 0; index < b->count; index++) {
            pano_list_push(result.as.obj, b->items[index]);
        }
        return result;
    }
    if (pano_is_number(left) && pano_is_number(right)) {
        if (left.tag == PANO_INT && right.tag == PANO_INT) {
            return pano_int_value(pano_add_int(left.as.i, right.as.i));
        }
        return pano_float_value(pano_as_double(left) + pano_as_double(right));
    }
    if (left.tag == PANO_STR || right.tag == PANO_STR) {
        return pano_str_concat(pano_str_from_c(pano_stringify(left)),
                              pano_str_from_c(pano_stringify(right)));
    }
    pano_throw("unsupported operands for '+'");
    return pano_null_value();
}

static PanoValue pano_sub_slow(PanoValue left, PanoValue right);

static inline PanoValue pano_sub(PanoValue left, PanoValue right) {
    if (left.tag == PANO_INT && right.tag == PANO_INT) {
        return pano_int_value(pano_sub_int(left.as.i, right.as.i));
    }
    return pano_sub_slow(left, right);
}

static PanoValue pano_sub_slow(PanoValue left, PanoValue right) {
    if (left.tag == PANO_SET && right.tag == PANO_SET) {
        return pano_set_difference(left.as.obj, right.as.obj);
    }
    if (!pano_is_number(left) || !pano_is_number(right)) {
        pano_throw("unsupported operands for '-'");
    }
    if (left.tag == PANO_INT && right.tag == PANO_INT) {
        return pano_int_value(pano_sub_int(left.as.i, right.as.i));
    }
    return pano_float_value(pano_as_double(left) - pano_as_double(right));
}

static PanoValue pano_mul_slow(PanoValue left, PanoValue right);

static inline PanoValue pano_mul(PanoValue left, PanoValue right) {
    if (left.tag == PANO_INT && right.tag == PANO_INT) {
        return pano_int_value(pano_mul_int(left.as.i, right.as.i));
    }
    return pano_mul_slow(left, right);
}

static PanoValue pano_str_repeat(PanoValue text, int64_t number) {
    if (number < 0) {
        pano_throw("'repeat' expects a non-negative count");
    }
    if (number >= 100000) {
        pano_throw("'repeat' count is too large");
    }
    PanoValue result = pano_str_new("", 0);
    for (int64_t index = 0; index < number; index++) {
        result = pano_str_concat(result, text);
    }
    return result;
}

static PanoValue pano_mul_slow(PanoValue left, PanoValue right) {
    if (left.tag == PANO_STR && right.tag == PANO_INT) {
        return pano_str_repeat(left, right.as.i);
    }
    if (left.tag == PANO_INT && right.tag == PANO_STR) {
        return pano_str_repeat(right, left.as.i);
    }
    if (!pano_is_number(left) || !pano_is_number(right)) {
        pano_throw("unsupported operands for '*'");
    }
    if (left.tag == PANO_INT && right.tag == PANO_INT) {
        return pano_int_value(pano_mul_int(left.as.i, right.as.i));
    }
    return pano_float_value(pano_as_double(left) * pano_as_double(right));
}

static int64_t pano_floor_div(int64_t left, int64_t right) {
    int64_t quotient = left / right;
    if ((left % right != 0) && ((left < 0) != (right < 0))) {
        quotient -= 1;
    }
    return quotient;
}

static PanoValue pano_div_slow(PanoValue left, PanoValue right);

static inline PanoValue pano_div(PanoValue left, PanoValue right) {
    if (left.tag == PANO_INT && right.tag == PANO_INT) {
        if (right.as.i == 0) {
            pano_throw("division by zero");
        }
        if (left.as.i == PANO_INT_MIN && right.as.i == -1) {
            return pano_int_value(pano_int_overflow());
        }
        return pano_int_value(pano_floor_div(left.as.i, right.as.i));
    }
    return pano_div_slow(left, right);
}

static PanoValue pano_div_slow(PanoValue left, PanoValue right) {
    if (!pano_is_number(left) || !pano_is_number(right)) {
        pano_throw("unsupported operands for '/'");
    }
    if (pano_as_double(right) == 0.0) {
        pano_throw("division by zero");
    }
    if (left.tag == PANO_INT && right.tag == PANO_INT) {
        if (left.as.i == PANO_INT_MIN && right.as.i == -1) {
            return pano_int_value(pano_int_overflow());
        }
        return pano_int_value(pano_floor_div(left.as.i, right.as.i));
    }
    return pano_float_value(pano_as_double(left) / pano_as_double(right));
}

static PanoValue pano_floordiv_slow(PanoValue left, PanoValue right);

static inline PanoValue pano_floordiv(PanoValue left, PanoValue right) {
    if (left.tag == PANO_INT && right.tag == PANO_INT) {
        if (right.as.i == 0) {
            pano_throw("division by zero");
        }
        if (left.as.i == PANO_INT_MIN && right.as.i == -1) {
            return pano_int_value(pano_int_overflow());
        }
        return pano_int_value(pano_floor_div(left.as.i, right.as.i));
    }
    return pano_floordiv_slow(left, right);
}

static PanoValue pano_floordiv_slow(PanoValue left, PanoValue right) {
    if (!pano_is_number(left) || !pano_is_number(right)) {
        pano_throw("unsupported operands for 'div'");
    }
    if (pano_as_double(right) == 0.0) {
        pano_throw("division by zero");
    }
    if (left.tag == PANO_INT && right.tag == PANO_INT) {
        if (left.as.i == PANO_INT_MIN && right.as.i == -1) {
            return pano_int_value(pano_int_overflow());
        }
        return pano_int_value(pano_floor_div(left.as.i, right.as.i));
    }
    return pano_float_value(floor(pano_as_double(left) / pano_as_double(right)));
}

static PanoValue pano_mod_slow(PanoValue left, PanoValue right);

static inline PanoValue pano_mod(PanoValue left, PanoValue right) {
    if (left.tag == PANO_INT && right.tag == PANO_INT) {
        if (right.as.i == 0) {
            pano_throw("division by zero");
        }
        return pano_int_value(pano_mod_int(left.as.i, right.as.i));
    }
    return pano_mod_slow(left, right);
}

static PanoValue pano_mod_slow(PanoValue left, PanoValue right) {
    if (!pano_is_number(left) || !pano_is_number(right)) {
        pano_throw("unsupported operands for '%'");
    }
    if (pano_as_double(right) == 0.0) {
        pano_throw("division by zero");
    }
    if (left.tag == PANO_INT && right.tag == PANO_INT) {
        return pano_int_value(pano_mod_int(left.as.i, right.as.i));
    }
    double a = pano_as_double(left);
    double b = pano_as_double(right);
    double rest = fmod(a, b);
    if (rest != 0.0 && ((rest < 0.0) != (b < 0.0))) {
        rest += b;
    }
    return pano_float_value(rest);
}

static PanoValue pano_pow(PanoValue left, PanoValue right) {
    if (!pano_is_number(left) || !pano_is_number(right)) {
        pano_throw("unsupported operands for '**'");
    }
    if (left.tag == PANO_INT && right.tag == PANO_INT) {
        int64_t base = left.as.i;
        int64_t exponent = right.as.i;
        if (exponent < 0) {
            return pano_float_value(pow((double)base, (double)exponent));
        }
        int64_t result = 1;
        for (int64_t step = 0; step < exponent; step++) {
            result = pano_mul_int(result, base);
        }
        return pano_int_value(result);
    }
    double base = pano_as_double(left);
    double exponent = pano_as_double(right);
    if (base < 0 && exponent != floor(exponent)) {
        pano_throw("cannot raise a negative number to a fractional power");
    }
    return pano_float_value(pow(base, exponent));
}

static PanoValue pano_compare_slow(PanoValue left, PanoValue right, int op);

static inline PanoValue pano_compare(PanoValue left, PanoValue right, int op) {
    if (left.tag == PANO_INT && right.tag == PANO_INT) {
        int64_t a = left.as.i;
        int64_t b = right.as.i;
        if (op == 0) {
            return pano_bool_value(a < b);
        }
        if (op == 1) {
            return pano_bool_value(a <= b);
        }
        if (op == 2) {
            return pano_bool_value(a > b);
        }
        return pano_bool_value(a >= b);
    }
    return pano_compare_slow(left, right, op);
}

static PanoValue pano_compare_slow(PanoValue left, PanoValue right, int op) {    if ((pano_is_number(left) && pano_is_number(right)) ||
        (left.tag == PANO_STR && right.tag == PANO_STR)) {
        int result;
        if (left.tag == PANO_INT && right.tag == PANO_INT) {
            result = left.as.i < right.as.i ? -1 : (left.as.i > right.as.i ? 1 : 0);
        } else if (left.tag == PANO_STR) {
            int order = strcmp(left.as.obj->data, right.as.obj->data);
            result = order < 0 ? -1 : (order > 0 ? 1 : 0);
        } else {
            double a = pano_as_double(left);
            double b = pano_as_double(right);
            result = a < b ? -1 : (a > b ? 1 : 0);
        }
        switch (op) {
        case 0:
            return pano_bool_value(result < 0);
        case 1:
            return pano_bool_value(result <= 0);
        case 2:
            return pano_bool_value(result > 0);
        default:
            return pano_bool_value(result >= 0);
        }
    }
    pano_throw("unsupported operands for '%s'",
              op == 0 ? "<" : (op == 1 ? "<=" : (op == 2 ? ">" : ">=")));
    return pano_null_value();
}

static PanoValue pano_bits(PanoValue left, PanoValue right, int op) {
    if (left.tag == PANO_SET && right.tag == PANO_SET) {
        if (op == 0) {
            return pano_set_intersection(left.as.obj, right.as.obj);
        }
        if (op == 1) {
            return pano_set_union(left.as.obj, right.as.obj);
        }
        if (op == 2) {
            PanoValue first = pano_set_difference(left.as.obj, right.as.obj);
            PanoValue second = pano_set_difference(right.as.obj, left.as.obj);
            return pano_set_union(first.as.obj, second.as.obj);
        }
    }
    if (left.tag != PANO_INT || right.tag != PANO_INT) {
        pano_throw("unsupported operands for '%s'",
                  op == 0 ? "&" : (op == 1 ? "|" : (op == 2 ? "^" :
                      (op == 3 ? "<<" : ">>"))));
    }
    int64_t a = left.as.i;
    int64_t b = right.as.i;
    switch (op) {
    case 0:
        return pano_int_value(a & b);
    case 1:
        return pano_int_value(a | b);
    case 2:
        return pano_int_value(a ^ b);
    default:
        if (b < 0) {
            pano_throw("negative shift count");
        }
        if (op == 3) {
            return pano_int_value(pano_shl_int(a, b));
        }
        return pano_int_value(pano_shr_int(a, b));
    }
}

static PanoValue pano_negate_slow(PanoValue value);

static inline PanoValue pano_negate(PanoValue value) {
    if (value.tag == PANO_INT) {
        if (value.as.i == PANO_INT_MIN) {
            return pano_int_value(pano_int_overflow());
        }
        return pano_int_value(-value.as.i);
    }
    return pano_negate_slow(value);
}

static PanoValue pano_negate_slow(PanoValue value) {
    if (!pano_is_number(value)) {
        pano_throw("unary '-' expects a number");
    }
    if (value.tag == PANO_INT) {
        if (value.as.i == PANO_INT_MIN) {
            return pano_int_value(pano_int_overflow());
        }
        return pano_int_value(-value.as.i);
    }
    return pano_float_value(-value.as.f);
}

static PanoValue pano_invert(PanoValue value) {
    if (value.tag != PANO_INT) {
        pano_throw("unary '~' expects an integer");
    }
    return pano_int_value(~value.as.i);
}

/* ------------------------------------------------------------------ */
/* The indexing and the slicing                                        */
/* ------------------------------------------------------------------ */

/* A string is stored as UTF-8 bytes, but a program counts characters:
 * `len("नमस्ते")` is 6, not 18. These two helpers are the only place
 * that knows the difference, so every string operation agrees with the
 * virtual machine. */

static size_t pano_utf8_count(const char *data, size_t bytes) {
    size_t count = 0;
    for (size_t index = 0; index < bytes; index++) {
        if (((unsigned char)data[index] & 0xC0) != 0x80) {
            count++;
        }
    }
    return count;
}

static size_t pano_utf8_byte_at(const char *data, size_t bytes, int64_t character) {
    size_t at = 0;
    int64_t seen = 0;
    while (at < bytes && seen < character) {
        at++;
        while (at < bytes && ((unsigned char)data[at] & 0xC0) == 0x80) {
            at++;
        }
        seen++;
    }
    return at;
}

static PanoValue pano_index(PanoValue object, PanoValue index) {
    if (object.tag == PANO_LIST) {
        if (index.tag != PANO_INT) {
            pano_throw("index must be an integer");
        }
        PanoObj *list = object.as.obj;
        if (index.as.i < 0 || (size_t)index.as.i >= list->count) {
            pano_throw("index %lld out of range", (long long)index.as.i);
        }
        return list->items[index.as.i];
    }
    if (object.tag == PANO_STR) {
        if (index.tag != PANO_INT) {
            pano_throw("index must be an integer");
        }
        PanoObj *text = object.as.obj;
        int64_t characters = (int64_t)pano_utf8_count(text->data, text->len);
        if (index.as.i < 0 || index.as.i >= characters) {
            pano_throw("index %lld out of range", (long long)index.as.i);
        }
        size_t from = pano_utf8_byte_at(text->data, text->len, index.as.i);
        size_t to = pano_utf8_byte_at(text->data, text->len, index.as.i + 1);
        return pano_str_new(text->data + from, to - from);
    }
    if (object.tag == PANO_BYTES) {
        if (index.tag != PANO_INT) {
            pano_throw("index must be an integer");
        }
        PanoObj *bytes = object.as.obj;
        if (index.as.i < 0 || (size_t)index.as.i >= bytes->len) {
            pano_throw("index %lld out of range", (long long)index.as.i);
        }
        return pano_int_value((unsigned char)bytes->data[index.as.i]);
    }
    if (object.tag == PANO_DICT) {
        return pano_dict_get(object.as.obj, index);
    }
    pano_throw("value is not indexable");
    return pano_null_value();
}

static void pano_store_index(PanoValue object, PanoValue index, PanoValue value) {
    if (object.tag == PANO_DICT) {
        pano_dict_set(object.as.obj, index, value);
        return;
    }
    if (object.tag != PANO_LIST) {
        pano_throw("can only assign into a list");
    }
    if (index.tag != PANO_INT) {
        pano_throw("list index must be an integer");
    }
    PanoObj *list = object.as.obj;
    if (index.as.i < 0 || (size_t)index.as.i >= list->count) {
        pano_throw("list index %lld out of range", (long long)index.as.i);
    }
    list->items[index.as.i] = value;
}

static void pano_check_slice_bounds(PanoValue start, PanoValue stop,
                                    PanoValue step) {
    const char *names[3] = { "start", "stop", "step" };
    PanoValue bounds[3] = { start, stop, step };
    for (int index = 0; index < 3; index++) {
        if (bounds[index].tag == PANO_NULL) {
            continue;
        }
        if (bounds[index].tag != PANO_INT) {
            pano_throw("slice %s must be an integer", names[index]);
        }
    }
    if (step.tag != PANO_NULL && step.as.i == 0) {
        pano_throw("slice step cannot be zero");
    }
}

/* The bounds of a slice, the way Python resolves them. */
static void pano_slice_indices(size_t length, PanoValue start, PanoValue stop,
                              PanoValue step, int64_t *first, int64_t *last,
                              int64_t *stride) {
    int64_t step_value = 1;
    if (step.tag != PANO_NULL) {
        step_value = step.as.i;
    }
    int64_t lower = 0;
    int64_t upper = (int64_t)length;
    if (step_value < 0) {
        lower = -1;
        upper = (int64_t)length - 1;
    }
    int64_t start_value;
    if (start.tag == PANO_NULL) {
        start_value = step_value < 0 ? upper : lower;
    } else {
        start_value = start.as.i;
        if (start_value < 0) {
            start_value += (int64_t)length;
            if (start_value < lower) {
                start_value = lower;
            }
            if (start_value > upper) {
                start_value = upper;
            }
        } else if (start_value > upper) {
            start_value = upper;
        }
    }
    int64_t stop_value;
    if (stop.tag == PANO_NULL) {
        stop_value = step_value < 0 ? lower : upper;
    } else {
        stop_value = stop.as.i;
        if (stop_value < 0) {
            stop_value += (int64_t)length;
            if (stop_value < lower) {
                stop_value = lower;
            }
            if (stop_value > upper) {
                stop_value = upper;
            }
        } else if (stop_value > upper) {
            stop_value = upper;
        }
    }
    *first = start_value;
    *last = stop_value;
    *stride = step_value;
}

static PanoValue pano_slice(PanoValue object, PanoValue start, PanoValue stop,
                           PanoValue step) {
    if (object.tag != PANO_LIST && object.tag != PANO_STR &&
        object.tag != PANO_BYTES) {
        pano_throw("value is not sliceable");
    }
    pano_check_slice_bounds(start, stop, step);
    size_t length = object.as.obj->len;
    if (object.tag == PANO_STR) {
        length = pano_utf8_count(object.as.obj->data, object.as.obj->len);
    } else if (object.tag == PANO_LIST) {
        length = object.as.obj->count;
    }
    int64_t first, last, stride;
    pano_slice_indices(length, start, stop, step, &first, &last, &stride);
    if (object.tag == PANO_BYTES) {
        char *data = object.as.obj->data;
        if (stride == 1) {
            if (last <= first) {
                return pano_bytes_view(data, 0);
            }
            return pano_bytes_view(data + first, (size_t)(last - first));
        }
        size_t out_len = 0;
        if (stride > 0 && last > first) {
            out_len = (size_t)((last - first - 1) / stride + 1);
        } else if (stride < 0 && first > last) {
            out_len = (size_t)((first - last - 1) / (-stride) + 1);
        }
        unsigned char *buf = (unsigned char *)pano_alloc(out_len ? out_len : 1);
        size_t pos = 0;
        if (stride > 0) {
            for (int64_t at = first; at < last; at += stride) {
                buf[pos++] = (unsigned char)data[at];
            }
        } else {
            for (int64_t at = first; at > last; at += stride) {
                buf[pos++] = (unsigned char)data[at];
            }
        }
        return pano_bytes_view((char *)buf, out_len);
    }
    if (object.tag == PANO_STR) {
        const char *data = object.as.obj->data;
        size_t bytes = object.as.obj->len;
        if (stride == 1) {
            size_t from = pano_utf8_byte_at(data, bytes, first);
            size_t to = pano_utf8_byte_at(data, bytes, last);
            return pano_str_new(data + from, to - from);
        }
        PanoValue result = pano_str_new("", 0);
        int64_t at = first;
        while ((stride > 0 && at < last) || (stride < 0 && at > last)) {
            size_t from = pano_utf8_byte_at(data, bytes, at);
            size_t to = pano_utf8_byte_at(data, bytes, at + 1);
            result = pano_str_concat(result, pano_str_new(data + from, to - from));
            at += stride;
        }
        return result;
    }
    PanoValue result = pano_list_new();
    if (stride > 0) {
        for (int64_t at = first; at < last; at += stride) {
            pano_list_push(result.as.obj, object.as.obj->items[at]);
        }
    } else {
        for (int64_t at = first; at > last; at += stride) {
            pano_list_push(result.as.obj, object.as.obj->items[at]);
        }
    }
    return result;
}

static void pano_store_slice(PanoValue object, PanoValue start, PanoValue stop,
                             PanoValue step, PanoValue value) {
    if (object.tag != PANO_LIST) {
        pano_throw("value is not sliceable");
    }
    if (value.tag != PANO_LIST) {
        pano_throw("can only assign a list to a slice");
    }
    pano_check_slice_bounds(start, stop, step);
    PanoObj *list = object.as.obj;
    int64_t first, last, stride;
    pano_slice_indices(list->count, start, stop, step, &first, &last, &stride);
    PanoObj *items = value.as.obj;
    if (stride == 1) {
        /* A simple slice: the list takes the new values, and its length
         * follows the length of the new values. */
        int64_t count = last - first;
        if (count < 0) {
            count = 0;
        }
        size_t tail = list->count - (size_t)(first + count);
        size_t new_count = list->count - (size_t)count + items->count;
        while (list->cap < new_count) {
            list->cap = list->cap * 2;
            PanoValue *grown =
                (PanoValue *)pano_alloc(sizeof(PanoValue) * list->cap);
            memcpy(grown, list->items, sizeof(PanoValue) * list->count);
            list->items = grown;
        }
        if (tail > 0) {
            memmove(list->items + first + items->count,
                    list->items + first + count,
                    tail * sizeof(PanoValue));
        }
        for (size_t index = 0; index < items->count; index++) {
            list->items[first + index] = items->items[index];
        }
        list->count = new_count;
        return;
    }
    int64_t count = 0;
    if (stride > 0) {
        for (int64_t at = first; at < last; at += stride) {
            count++;
        }
    } else {
        for (int64_t at = first; at > last; at += stride) {
            count++;
        }
    }
    if ((size_t)count != items->count) {
        pano_throw(
            "attempt to assign sequence of size %zu to extended slice of "
            "size %lld", items->count, (long long)count);
    }
    int64_t index = 0;
    if (stride > 0) {
        for (int64_t at = first; at < last; at += stride) {
            list->items[at] = items->items[index++];
        }
    } else {
        for (int64_t at = first; at > last; at += stride) {
            list->items[at] = items->items[index++];
        }
    }
}

/* ------------------------------------------------------------------ */
/* The patterns                                                        */
/* ------------------------------------------------------------------ */

/* A pattern of a match statement, as the emitter writes it.  The emitter
 * turns the plan of a pattern into this shape, and the runtime tests a
 * value against it. */
typedef struct PanoPlan {
    int kind;
    PanoValue literal;          /* the value of a literal, the name of a type */
    const char *name;          /* the name of a binding */
    PanoValue low;              /* the low bound of a range */
    PanoValue high;             /* the high bound of a range */
    const struct PanoPlan *const *items;   /* the items of a list or of an or */
    int count;
    const char *const *keys;    /* the keys of a dictionary */
    const struct PanoPlan *const *values;  /* the plans of the values */
    const struct PanoPlan *tail; /* the tail of a list */
} PanoPlan;

#define PANO_PLAN_LITERAL 1
#define PANO_PLAN_WILDCARD 2
#define PANO_PLAN_BINDING 3
#define PANO_PLAN_TYPE 4
#define PANO_PLAN_RANGE 5
#define PANO_PLAN_LIST 6
#define PANO_PLAN_DICT 7
#define PANO_PLAN_OR 8
#define PANO_PLAN_STRUCT 9

/* The names a pattern binds.  They are collected first and applied after,
 * so a pattern that fails halfway leaves nothing behind. */
typedef struct PanoMatchList {
    PanoBinding *items;
    int count;
    int cap;
} PanoMatchList;

static void pano_match_push(PanoMatchList *list, const char *name,
                            PanoValue value) {
    if (list->count >= list->cap) {
        int cap = list->cap == 0 ? 8 : list->cap * 2;
        PanoBinding *items =
            (PanoBinding *)pano_alloc(sizeof(PanoBinding) * (size_t)cap);
        if (list->count > 0) {
            memcpy(items, list->items,
                   sizeof(PanoBinding) * (size_t)list->count);
        }
        list->items = items;
        list->cap = cap;
    }
    list->items[list->count].name = name;
    list->items[list->count].value = value;
    list->items[list->count].mutable = 1;
    list->count++;
}

/* The name of the type of a value, as the type patterns use it. */
static const char *pano_pattern_type_name(PanoValue value) {
    if (value.tag == PANO_FUNC || value.tag == PANO_BUILTIN) {
        return "fn";
    }
    return pano_type_name(value);
}

/* Whether a number is smaller than another one. */
static int pano_number_less(PanoValue left, PanoValue right) {
    if (left.tag == PANO_INT && right.tag == PANO_INT) {
        return left.as.i < right.as.i;
    }
    return pano_as_double(left) < pano_as_double(right);
}

static int pano_match_plan(PanoValue value, const PanoPlan *plan,
                           PanoMatchList *out);

static int pano_match_list(PanoValue value, const PanoPlan *plan,
                           PanoMatchList *out) {
    PanoObj *list = value.as.obj;
    int index;
    if (plan->tail == NULL) {
        if (list->count != (size_t)plan->count) {
            return 0;
        }
    } else if (list->count < (size_t)plan->count) {
        return 0;
    }
    for (index = 0; index < plan->count; index++) {
        if (!pano_match_plan(list->items[index], plan->items[index], out)) {
            return 0;
        }
    }
    if (plan->tail != NULL) {
        /* The tail takes the rest of the list. */
        PanoValue rest = pano_list_new();
        for (size_t item = (size_t)plan->count; item < list->count; item++) {
            pano_list_push(rest.as.obj, list->items[item]);
        }
        return pano_match_plan(rest, plan->tail, out);
    }
    return 1;
}

static int pano_match_plan(PanoValue value, const PanoPlan *plan,
                           PanoMatchList *out) {
    switch (plan->kind) {
    case PANO_PLAN_LITERAL:
        return pano_values_equal(value, plan->literal);
    case PANO_PLAN_WILDCARD:
        return 1;
    case PANO_PLAN_BINDING:
        pano_match_push(out, plan->name, value);
        return 1;
    case PANO_PLAN_TYPE:
        if (plan->literal.tag != PANO_STR) {
            return 0;
        }
        return strcmp(pano_pattern_type_name(value),
                      plan->literal.as.obj->data) == 0;
    case PANO_PLAN_RANGE: {
        int after_low;
        int before_high;
        if (!pano_is_number(value) || !pano_is_number(plan->low)
                || !pano_is_number(plan->high)) {
            return 0;
        }
        after_low = pano_number_less(plan->low, value)
            || pano_values_equal(plan->low, value);
        before_high = pano_number_less(value, plan->high)
            || pano_values_equal(value, plan->high);
        return after_low && before_high;
    }
    case PANO_PLAN_LIST:
        if (value.tag != PANO_LIST) {
            return 0;
        }
        return pano_match_list(value, plan, out);
    case PANO_PLAN_DICT:
        if (value.tag != PANO_DICT) {
            return 0;
        }
        for (int index = 0; index < plan->count; index++) {
            PanoValue key = pano_str_from_c(plan->keys[index]);
            PanoObj *dict = value.as.obj;
            if (!pano_dict_has(dict, key)) {
                return 0;
            }
            if (!pano_match_plan(pano_dict_get(dict, key), plan->values[index],
                                out)) {
                return 0;
            }
        }
        return 1;
    case PANO_PLAN_OR: {
        for (int index = 0; index < plan->count; index++) {
            PanoMatchList found = { NULL, 0, 0 };
            if (pano_match_plan(value, plan->items[index], &found)) {
                for (int item = 0; item < found.count; item++) {
                    pano_match_push(out, found.items[item].name,
                                   found.items[item].value);
                }
                return 1;
            }
        }
        return 0;
    }
    case PANO_PLAN_STRUCT: {
        /* A struct of the named type, with its fields matched the way
         * the entries of a dict are matched. */
        if (value.tag != PANO_STRUCT) {
            return 0;
        }
        if (plan->literal.tag != PANO_STR) {
            return 0;
        }
        PanoObj *object = value.as.obj;
        if (strcmp(object->name, plan->literal.as.obj->data) != 0) {
            return 0;
        }
        for (int index = 0; index < plan->count; index++) {
            int at = pano_struct_field(object, plan->keys[index]);
            if (at < 0) {
                return 0;
            }
            if (!pano_match_plan(object->field_values[at],
                                plan->values[index], out)) {
                return 0;
            }
        }
        return 1;
    }
    }
    return 0;
}

/* ------------------------------------------------------------------ */
/* The unpacking                                                       */
/* ------------------------------------------------------------------ */

/* The plan of an unpacking is a text: one letter per target, `l` for a
 * target and `s` for a star.  The values fill the registers from the
 * last one to the first one, the way the register machine does. */
static void pano_unpack(PanoValue value, const char *plan, PanoValue *out) {
    size_t count = strlen(plan);
    if (value.tag == PANO_STR) {
        PanoObj *text = value.as.obj;
        size_t total = pano_utf8_count(text->data, text->len);
        PanoValue *items =
            (PanoValue *)pano_alloc(sizeof(PanoValue) * (total ? total : 1));
        size_t byte = 0;
        for (size_t index = 0; index < total; index++) {
            size_t end = byte + 1;
            while (end < text->len &&
                   ((unsigned char)text->data[end] & 0xC0) == 0x80) {
                end++;
            }
            items[index] = pano_str_new(text->data + byte, end - byte);
            byte = end;
        }
        size_t required = 0;
        for (size_t index = 0; index < count; index++) {
            if (plan[index] != 's') {
                required++;
            }
        }
        if (total < required) {
            pano_throw("not enough values to unpack (expected %zu, got %zu)",
                      required, total);
        }
        if (total > required && strchr(plan, 's') == NULL) {
            pano_throw("too many values to unpack (expected %zu)", required);
        }
        size_t star_at = count;
        size_t trailing = 0;
        for (size_t index = 0; index < count; index++) {
            if (plan[index] == 's') {
                star_at = index;
                break;
            }
        }
        for (size_t index = star_at + 1; index < count; index++) {
            if (plan[index] != 's') {
                trailing++;
            }
        }
        size_t at = 0;
        for (size_t index = 0; index < count; index++) {
            if (plan[index] == 's') {
                size_t end = total - trailing;
                PanoValue list = pano_list_new();
                for (size_t item = at; item < end; item++) {
                    pano_list_push(list.as.obj, items[item]);
                }
                at = end;
                out[count - index - 1] = list;
            } else {
                out[count - index - 1] = items[at++];
            }
        }
        return;
    }
    if (value.tag != PANO_LIST) {
        pano_throw("cannot unpack %s",
                  value.tag == PANO_NULL ? "null" :
                  (value.tag == PANO_BOOL ? "boolean" :
                   (pano_is_number(value) ? "number" :
                    (value.tag == PANO_STR ? "string" : "value"))));
    }
    PanoObj *list = value.as.obj;
    size_t required = 0;
    for (size_t index = 0; index < count; index++) {
        if (plan[index] != 's') {
            required++;
        }
    }
    if (list->count < required) {
        pano_throw("not enough values to unpack (expected %zu, got %zu)",
                  required, list->count);
    }
    size_t star_at = count;
    size_t trailing = 0;
    for (size_t index = 0; index < count; index++) {
        if (plan[index] == 's') {
            star_at = index;
            break;
        }
    }
    if (star_at == count && list->count > required) {
        pano_throw("too many values to unpack (expected %zu)", required);
    }
    for (size_t index = star_at + 1; index < count; index++) {
        if (plan[index] != 's') {
            trailing++;
        }
    }
    size_t at = 0;
    for (size_t index = 0; index < count; index++) {
        if (plan[index] == 's') {
            size_t end = list->count - trailing;
            PanoValue items = pano_list_new();
            for (size_t item = at; item < end; item++) {
                pano_list_push(items.as.obj, list->items[item]);
            }
            at = end;
            out[count - index - 1] = items;
        } else {
            out[count - index - 1] = list->items[at++];
        }
    }
}

/* ------------------------------------------------------------------ */
/* The format of a value                                               */
/* ------------------------------------------------------------------ */

static char *pano_group_digits(const char *text) {
    int negative = text[0] == '-';
    const char *start = negative ? text + 1 : text;
    size_t len = strlen(start);
    size_t groups = (len + 2) / 3;
    size_t size = len + groups + 2;
    char *out = (char *)pano_alloc(size);
    size_t at = 0;
    if (negative) {
        out[at++] = '-';
    }
    size_t first = len % 3;
    if (first == 0) {
        first = 3;
    }
    size_t index = 0;
    while (index < first) {
        out[at++] = start[index++];
    }
    while (index < len) {
        out[at++] = ',';
        out[at++] = start[index++];
        out[at++] = start[index++];
        out[at++] = start[index++];
    }
    out[at] = '\0';
    return out;
}

static char *pano_pad(const char *text, char fill, char align, int width) {
    size_t len = strlen(text);
    if ((int)len >= width) {
        return (char *)text;
    }
    int padding = width - (int)len;
    char *out = (char *)pano_alloc((size_t)width + 1);
    size_t at = 0;
    if (align == '<') {
        memcpy(out, text, len);
        at = len;
        while ((int)at < width) {
            out[at++] = fill;
        }
    } else if (align == '^') {
        int left = padding / 2;
        for (int index = 0; index < left; index++) {
            out[at++] = fill;
        }
        memcpy(out + at, text, len);
        at += len;
        while ((int)at < width) {
            out[at++] = fill;
        }
    } else {
        for (int index = 0; index < padding; index++) {
            out[at++] = fill;
        }
        memcpy(out + at, text, len);
        at += len;
    }
    out[at] = '\0';
    return out;
}

/* The value of a format specification, the way the runtime formats it. */
static char *pano_format_value(PanoValue value, const char *spec) {
    if (spec == NULL || spec[0] == '\0') {
        return pano_stringify(value);
    }
    size_t spec_len = strlen(spec);
    char fill = ' ';
    char align = 0;
    size_t index = 0;
    if (spec_len >= 2 && strchr("<>=^", spec[1])) {
        fill = spec[0];
        align = spec[1];
        index = 2;
    } else if (strchr("<>=^", spec[0])) {
        align = spec[0];
        index = 1;
    }
    char sign = 0;
    if (index < spec_len && strchr("+- ", spec[index])) {
        sign = spec[index];
        index++;
    }
    if (index < spec_len && spec[index] == '#') {
        index++;
    }
    int zero = 0;
    if (index < spec_len && spec[index] == '0') {
        zero = 1;
        index++;
    }
    int width = 0;
    while (index < spec_len && isdigit((unsigned char)spec[index])) {
        width = width * 10 + (spec[index] - '0');
        index++;
    }
    int grouping = 0;
    if (index < spec_len && spec[index] == ',') {
        grouping = 1;
        index++;
    }
    int precision = -1;
    if (index < spec_len && spec[index] == '.') {
        index++;
        precision = 0;
        while (index < spec_len && isdigit((unsigned char)spec[index])) {
            precision = precision * 10 + (spec[index] - '0');
            index++;
        }
    }
    char kind = 0;
    if (index < spec_len) {
        kind = spec[index];
        index++;
    }
    if (index != spec_len) {
        pano_throw("invalid format spec '%s'", spec);
    }
    char *text = NULL;
    int negative = 0;
    if (value.tag == PANO_BOOL) {
        const char *label = value.as.b ? "true" : "false";
        size_t label_len = strlen(label);
        text = (char *)pano_alloc(label_len + 1);
        memcpy(text, label, label_len + 1);
    } else if (value.tag == PANO_INT) {
        char buffer[512];
        negative = value.as.i < 0;
        uint64_t number = negative ? (uint64_t)0 - (uint64_t)value.as.i
                                   : (uint64_t)value.as.i;
        if (kind == 0 || kind == 'd') {
            snprintf(buffer, sizeof(buffer), "%llu", (unsigned long long)number);
        } else if (kind == 'x') {
            snprintf(buffer, sizeof(buffer), "%llx", (unsigned long long)number);
        } else if (kind == 'X') {
            snprintf(buffer, sizeof(buffer), "%llX", (unsigned long long)number);
        } else if (kind == 'o') {
            snprintf(buffer, sizeof(buffer), "%llo", (unsigned long long)number);
        } else if (kind == 'b') {
            char bits[80];
            int at = 0;
            if (number == 0) {
                bits[at++] = '0';
            }
            while (number > 0 && at < 78) {
                bits[at++] = (char)('0' + (number & 1));
                number >>= 1;
            }
            for (int position = 0; position < at; position++) {
                buffer[position] = bits[at - position - 1];
            }
            buffer[at] = '\0';
        } else if (kind == 'c') {
            snprintf(buffer, sizeof(buffer), "%c", (int)number);
        } else if (kind == 'f' || kind == 'F' || kind == 'e' || kind == 'E' ||
                   kind == 'g' || kind == 'G') {
            char fmt[16];
            snprintf(fmt, sizeof(fmt), "%%.*%c", kind);
            snprintf(buffer, sizeof(buffer), fmt,
                     precision < 0 ? 6 : precision, fabs((double)value.as.i));
        } else {
            snprintf(buffer, sizeof(buffer), "%llu", (unsigned long long)number);
        }
        size_t text_len = strlen(buffer);
        text = (char *)pano_alloc(text_len + 1);
        memcpy(text, buffer, text_len + 1);
    } else if (value.tag == PANO_FLOAT) {
        negative = value.as.f < 0;
        double magnitude = fabs(value.as.f);
        if (kind == 0 || kind == 'd') {
            char *formatted = (char *)pano_alloc(64);
            pano_format_float(formatted, 64, magnitude);
            text = formatted;
        } else if (kind == 'f' || kind == 'F' || kind == 'e' || kind == 'E' ||
                   kind == 'g' || kind == 'G') {
            char buffer[512];
            char fmt[16];
            snprintf(fmt, sizeof(fmt), "%%.*%c", kind);
            snprintf(buffer, sizeof(buffer), fmt,
                     precision < 0 ? 6 : precision, magnitude);
            size_t text_len = strlen(buffer);
            text = (char *)pano_alloc(text_len + 1);
            memcpy(text, buffer, text_len + 1);
        } else if (kind == '%') {
            char buffer[512];
            snprintf(buffer, sizeof(buffer), "%.*f%%",
                     precision < 0 ? 6 : precision, magnitude * 100.0);
            size_t text_len = strlen(buffer);
            text = (char *)pano_alloc(text_len + 1);
            memcpy(text, buffer, text_len + 1);
        } else {
            char *formatted = (char *)pano_alloc(64);
            pano_format_float(formatted, 64, magnitude);
            text = formatted;
        }
    } else if (value.tag == PANO_STR) {
        size_t len = value.as.obj->len;
        if (precision >= 0 && (size_t)precision < len) {
            len = (size_t)precision;
        }
        char *copy = (char *)pano_alloc(len + 1);
        if (len > 0) {
            memcpy(copy, value.as.obj->data, len);
        }
        copy[len] = '\0';
        text = copy;
    } else {
        text = pano_stringify(value);
    }
    if (negative || sign == '+' || sign == ' ') {
        char prefix = negative ? '-' : sign;
        size_t text_len = strlen(text);
        char *signed_text = (char *)pano_alloc(text_len + 2);
        signed_text[0] = prefix;
        memcpy(signed_text + 1, text, text_len + 1);
        text = signed_text;
    }
    if (grouping) {
        text = pano_group_digits(text);
    }
    if (!align) {
        if (zero) {
            align = '=';
            fill = '0';
        } else if (kind && kind != 's' && kind != 'c') {
            align = '>';
        } else {
            align = '<';
        }
    }
    if (align == '=') {
        int sign_len = (text[0] == '-' || text[0] == '+' || text[0] == ' ') ? 1 : 0;
        int len = (int)strlen(text);
        if (len < width) {
            char *out = (char *)pano_alloc((size_t)width + 1);
            memcpy(out, text, (size_t)sign_len);
            for (int index = sign_len; index < width - (len - sign_len); index++) {
                out[index] = fill;
            }
            memcpy(out + width - (len - sign_len), text + sign_len,
                   (size_t)(len - sign_len));
            out[width] = '\0';
            return out;
        }
        return text;
    }
    return pano_pad(text, fill, align, width);
}

static PanoValue pano_format(PanoValue value, const char *spec, const char *conv,
                            const char *source_text) {
    if (source_text != NULL) {
        char *part = pano_format_value(value, spec);
        size_t size = strlen(source_text) + strlen(part) + 1;
        char *out = (char *)pano_alloc(size);
        snprintf(out, size, "%s%s", source_text, part);
        return pano_str_from_c(out);
    }
    if (conv != NULL && strcmp(conv, "r") == 0) {
        return pano_str_from_c(pano_repr(value));
    }
    if (conv != NULL && strcmp(conv, "s") == 0) {
        return pano_str_from_c(pano_stringify(value));
    }
    return pano_str_from_c(pano_format_value(value, spec));
}

/* ------------------------------------------------------------------ */
/* The functions and the builtins                                      */
/* ------------------------------------------------------------------ */

static PanoValue pano_call(PanoValue callee, PanoValue *args, int count,
                          PanoValue kwargs);

static PanoValue pano_make_function(const char *name, PanoFn fn, PanoEnv *closure,
                                  const PanoParam *params, int param_count,
                                  int needs_env) {
    PanoObj *object = pano_new_obj(PANO_FUNC);
    object->name = name;
    object->fn = fn;
    object->closure = closure;
    object->params = params;
    object->param_count = param_count;
    object->needs_env = needs_env;
    return pano_obj_value(object);
}

static PanoValue pano_make_builtin(const char *name, PanoBuiltinFn fn) {
    PanoObj *object = pano_new_obj(PANO_BUILTIN);
    object->name = name;
    object->builtin = fn;
    return pano_obj_value(object);
}

static PanoValue pano_builtin_print(PanoValue *args, int count) {
    size_t size = 1;
    for (int index = 0; index < count; index++) {
        size += strlen(pano_stringify(args[index])) + 1;
    }
    char *out = (char *)pano_alloc(size);
    size_t at = 0;
    for (int index = 0; index < count; index++) {
        if (index) {
            out[at++] = ' ';
        }
        const char *text = pano_stringify(args[index]);
        size_t len = strlen(text);
        memcpy(out + at, text, len);
        at += len;
    }
    out[at] = '\0';
    printf("%s\n", out);
    return pano_null_value();
}

static PanoValue pano_builtin_len(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("len() expects 1 argument");
    }
    if (args[0].tag == PANO_STR) {
        return pano_int_value((int64_t)pano_utf8_count(args[0].as.obj->data,
                                                     args[0].as.obj->len));
    }
    if (args[0].tag == PANO_LIST) {
        return pano_int_value((int64_t)args[0].as.obj->count);
    }
    if (args[0].tag == PANO_DICT) {
        return pano_int_value((int64_t)args[0].as.obj->count);
    }
    if (args[0].tag == PANO_BYTES) {
        return pano_int_value((int64_t)args[0].as.obj->len);
    }
    pano_throw("len() expects a string, a list or a dict");
    return pano_null_value();
}

static PanoValue pano_builtin_str(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("str() expects 1 argument");
    }
    return pano_str_from_c(pano_stringify(args[0]));
}

static PanoValue pano_builtin_bool(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("bool() expects 1 argument");
    }
    return pano_bool_value(pano_truthy(args[0]));
}

static PanoValue pano_builtin_type_of(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("type_of() expects 1 argument");
    }
    return pano_str_from_c(pano_public_type_name(args[0]));
}

static PanoValue pano_builtin_float(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("float() expects 1 argument");
    }
    PanoValue value = args[0];
    if (value.tag == PANO_BOOL) {
        return pano_float_value(value.as.b ? 1.0 : 0.0);
    }
    if (value.tag == PANO_INT) {
        return pano_float_value((double)value.as.i);
    }
    if (value.tag == PANO_FLOAT) {
        return value;
    }
    if (value.tag == PANO_STR) {
        char *end = NULL;
        double number = strtod(value.as.obj->data, &end);
        if (!end || *end != '\0' || end == value.as.obj->data) {
            pano_throw("cannot convert '%s' to float", value.as.obj->data);
        }
        return pano_float_value(number);
    }
    pano_throw("cannot convert value to float");
    return pano_null_value();
}

static PanoValue pano_builtin_int(PanoValue *args, int count) {
    if (count != 1 && count != 2) {
        pano_throw("int() expects 1 or 2 arguments");
    }
    PanoValue value = args[0];
    int base = 10;
    if (count == 2) {
        if (args[1].tag != PANO_INT) {
            pano_throw("int() expects base as int");
        }
        base = (int)args[1].as.i;
        if (base < 2 || base > 36) {
            pano_throw("int() base must be between 2 and 36");
        }
    }
    if (value.tag == PANO_BOOL) {
        return pano_int_value(value.as.b ? 1 : 0);
    }
    if (value.tag == PANO_INT) {
        return value;
    }
    if (value.tag == PANO_FLOAT) {
        double number = value.as.f;
        if (!(number >= -9223372036854775808.0 && number < 9223372036854775808.0)) {
            pano_throw("integer out of range");
        }
        return pano_int_value((int64_t)number);
    }
    if (value.tag == PANO_STR) {
        const char *text = value.as.obj->data;
        while (isspace((unsigned char)*text)) {
            text++;
        }
        char *end = NULL;
        errno = 0;
        long long number = strtoll(text, &end, base);
        if (!end || end == text) {
            pano_throw("cannot convert '%s' to int", value.as.obj->data);
        }
        while (isspace((unsigned char)*end)) {
            end++;
        }
        if (*end != '\0') {
            pano_throw("cannot convert '%s' to int", value.as.obj->data);
        }
        if (errno == ERANGE) {
            pano_throw("integer out of range");
        }
        return pano_int_value((int64_t)number);
    }
    pano_throw("cannot convert value to int");
    return pano_null_value();
}

static PanoValue pano_builtin_abs(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("abs() expects 1 argument");
    }
    if (args[0].tag == PANO_INT) {
        int64_t number = args[0].as.i;
        if (number == PANO_INT_MIN) {
            return pano_int_value(pano_int_overflow());
        }
        return pano_int_value(number < 0 ? -number : number);
    }
    if (args[0].tag == PANO_FLOAT) {
        return pano_float_value(fabs(args[0].as.f));
    }
    pano_throw("abs() expects a number");
    return pano_null_value();
}

/* The comparison of the sorting builtins.  The message is the one of
   the machine, so a program that sorts two dictionaries fails the same
   way under both engines. */
static int pano_sort_less(PanoValue left, PanoValue right) {
    if (left.tag == PANO_BOOL || right.tag == PANO_BOOL) {
        pano_throw("cannot compare a bool with a number");
    }
    if (pano_is_number(left) && pano_is_number(right)) {
        if (left.tag == PANO_INT && right.tag == PANO_INT) {
            return left.as.i < right.as.i;
        }
        return pano_as_double(left) < pano_as_double(right);
    }
    if (left.tag == PANO_STR && right.tag == PANO_STR) {
        return strcmp(left.as.obj->data, right.as.obj->data) < 0;
    }
    pano_throw("cannot compare a %s with a %s", pano_type_name(left),
              pano_type_name(right));
    return 0;
}

/* The merge sort of the `sorted` builtin.  The sort is a merge, so the
   order of two values that compare equal is the order they had: the
   sort of a list is stable. */
static void pano_merge_sort(PanoValue *values, PanoValue *scratch, int count) {
    if (count < 2) {
        return;
    }
    int middle = count / 2;
    pano_merge_sort(values, scratch, middle);
    pano_merge_sort(values + middle, scratch, count - middle);
    int left = 0;
    int right = middle;
    int at = 0;
    while (left < middle && right < count) {
        if (pano_sort_less(values[right], values[left])) {
            scratch[at++] = values[right++];
        } else {
            scratch[at++] = values[left++];
        }
    }
    while (left < middle) {
        scratch[at++] = values[left++];
    }
    while (right < count) {
        scratch[at++] = values[right++];
    }
    for (int index = 0; index < count; index++) {
        values[index] = scratch[index];
    }
}

static PanoValue pano_builtin_min(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("min() expects 1 argument");
    }
    if (args[0].tag != PANO_LIST) {
        pano_throw("min() expects a list");
    }
    PanoObj *list = args[0].as.obj;
    if (list->count < 1) {
        pano_throw("min() expects a list with at least one value");
    }
    PanoValue best = list->items[0];
    for (int index = 1; index < list->count; index++) {
        if (pano_sort_less(list->items[index], best)) {
            best = list->items[index];
        }
    }
    return best;
}

static PanoValue pano_builtin_max(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("max() expects 1 argument");
    }
    if (args[0].tag != PANO_LIST) {
        pano_throw("max() expects a list");
    }
    PanoObj *list = args[0].as.obj;
    if (list->count < 1) {
        pano_throw("max() expects a list with at least one value");
    }
    PanoValue best = list->items[0];
    for (int index = 1; index < list->count; index++) {
        if (pano_sort_less(best, list->items[index])) {
            best = list->items[index];
        }
    }
    return best;
}

static PanoValue pano_builtin_sum(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("sum() expects 1 argument");
    }
    if (args[0].tag != PANO_LIST) {
        pano_throw("sum() expects a list");
    }
    PanoObj *list = args[0].as.obj;
    PanoValue total = pano_int_value(0);
    for (int index = 0; index < list->count; index++) {
        PanoValue item = list->items[index];
        if (item.tag == PANO_BOOL || !pano_is_number(item)) {
            pano_throw("sum() expects a list of numbers");
        }
        total = pano_add(total, item);
    }
    return total;
}

static PanoValue pano_builtin_any(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("any() expects 1 argument");
    }
    if (args[0].tag != PANO_LIST) {
        pano_throw("any() expects a list");
    }
    PanoObj *list = args[0].as.obj;
    for (int index = 0; index < list->count; index++) {
        if (pano_truthy(list->items[index])) {
            return pano_bool_value(1);
        }
    }
    return pano_bool_value(0);
}

static PanoValue pano_builtin_all(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("all() expects 1 argument");
    }
    if (args[0].tag != PANO_LIST) {
        pano_throw("all() expects a list");
    }
    PanoObj *list = args[0].as.obj;
    for (int index = 0; index < list->count; index++) {
        if (!pano_truthy(list->items[index])) {
            return pano_bool_value(0);
        }
    }
    return pano_bool_value(1);
}

static PanoValue pano_builtin_zip(PanoValue *args, int count) {
    if (count != 2) {
        pano_throw("zip() expects 2 arguments");
    }
    if (args[0].tag != PANO_LIST || args[1].tag != PANO_LIST) {
        pano_throw("zip() expects two lists");
    }
    PanoObj *left = args[0].as.obj;
    PanoObj *right = args[1].as.obj;
    int pairs = left->count < right->count ? left->count : right->count;
    PanoValue result = pano_list_new();
    for (int index = 0; index < pairs; index++) {
        PanoValue pair = pano_list_new();
        pano_list_push(pair.as.obj, left->items[index]);
        pano_list_push(pair.as.obj, right->items[index]);
        pano_list_push(result.as.obj, pair);
    }
    return result;
}

static PanoValue pano_builtin_enumerate(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("enumerate() expects 1 argument");
    }
    if (args[0].tag != PANO_LIST) {
        pano_throw("enumerate() expects a list");
    }
    PanoObj *list = args[0].as.obj;
    PanoValue result = pano_list_new();
    for (int index = 0; index < list->count; index++) {
        PanoValue pair = pano_list_new();
        pano_list_push(pair.as.obj, pano_int_value(index));
        pano_list_push(pair.as.obj, list->items[index]);
        pano_list_push(result.as.obj, pair);
    }
    return result;
}

static PanoValue pano_builtin_sorted(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("sorted() expects 1 argument");
    }
    if (args[0].tag != PANO_LIST) {
        pano_throw("sorted() expects a list");
    }
    PanoObj *list = args[0].as.obj;
    int size = list->count;
    PanoValue result = pano_list_new();
    for (int index = 0; index < size; index++) {
        pano_list_push(result.as.obj, list->items[index]);
    }
    if (size > 1) {
        PanoValue *scratch = (PanoValue *)pano_alloc(sizeof(PanoValue) * (size_t)size);
        pano_merge_sort(result.as.obj->items, scratch, size);
    }
    return result;
}

static PanoValue pano_builtin_reversed(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("reversed() expects 1 argument");
    }
    if (args[0].tag != PANO_LIST) {
        pano_throw("reversed() expects a list");
    }
    PanoObj *list = args[0].as.obj;
    PanoValue result = pano_list_new();
    for (int index = list->count - 1; index >= 0; index--) {
        pano_list_push(result.as.obj, list->items[index]);
    }
    return result;
}

static PanoValue pano_builtin_range(PanoValue *args, int count) {
    if (count < 1 || count > 3) {
        pano_throw("range() expects 1, 2 or 3 arguments");
    }
    for (int index = 0; index < count; index++) {
        if (args[index].tag != PANO_INT) {
            pano_throw("range() expects integer arguments");
        }
    }
    int64_t start = count == 1 ? 0 : args[0].as.i;
    int64_t stop = count == 1 ? args[0].as.i : args[1].as.i;
    int64_t step = count == 3 ? args[2].as.i : 1;
    if (step == 0) {
        pano_throw("range() step argument must not be zero");
    }
    PanoValue result = pano_list_new();
    int64_t length = step > 0 ? (stop - start + step - 1) / step
                              : (start - stop - step - 1) / (-step);
    if (length > 0) {
        pano_list_reserve(result.as.obj, (size_t)length);
    }
    if (step > 0) {
        for (int64_t at = start; at < stop; at += step) {
            pano_list_push(result.as.obj, pano_int_value(at));
        }
    } else {
        for (int64_t at = start; at > stop; at += step) {
            pano_list_push(result.as.obj, pano_int_value(at));
        }
    }
    return result;
}

static PanoValue pano_builtin_chr(PanoValue *args, int count) {
    if (count != 1 || args[0].tag != PANO_INT) {
        pano_throw("chr() expects an int");
    }
    int64_t code = args[0].as.i;
    if (code < 0 || code > 0x10FFFF) {
        pano_throw("chr() argument out of range");
    }
    char out[5];
    int size = 0;
    unsigned int value = (unsigned int)code;
    if (value < 0x80) {
        out[size++] = (char)value;
    } else if (value < 0x800) {
        out[size++] = (char)(0xC0 | (value >> 6));
        out[size++] = (char)(0x80 | (value & 0x3F));
    } else if (value < 0x10000) {
        out[size++] = (char)(0xE0 | (value >> 12));
        out[size++] = (char)(0x80 | ((value >> 6) & 0x3F));
        out[size++] = (char)(0x80 | (value & 0x3F));
    } else {
        out[size++] = (char)(0xF0 | (value >> 18));
        out[size++] = (char)(0x80 | ((value >> 12) & 0x3F));
        out[size++] = (char)(0x80 | ((value >> 6) & 0x3F));
        out[size++] = (char)(0x80 | (value & 0x3F));
    }
    return pano_str_new(out, (size_t)size);
}

/* ------------------------------------------------------------------ */
/* The files                                                            */
/* ------------------------------------------------------------------ */

/* The path of a file is a string, the same way the machine wants it. */
static const char *pano_file_path(const char *name, PanoValue value) {
    if (value.tag != PANO_STR) {
        pano_throw("%s() expects a string path", name);
    }
    return value.as.obj->data;
}

static PanoValue pano_builtin_read_file(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("read_file() expects 1 argument, got %d", count);
    }
    const char *path = pano_file_path("read_file", args[0]);
    FILE *handle = fopen(path, "rb");
    if (handle == NULL) {
        pano_throw("cannot read '%s': %s", path, strerror(errno));
    }
    size_t size = 0;
    size_t room = 4096;
    char *data = (char *)pano_alloc(room);
    for (;;) {
        if (size + 1 >= room) {
            room = room * 2;
            char *bigger = (char *)pano_alloc(room);
            memcpy(bigger, data, size);
            data = bigger;
        }
        size_t got = fread(data + size, 1, room - size - 1, handle);
        size += got;
        if (got == 0) {
            break;
        }
    }
    fclose(handle);
    data[size] = '\0';
    return pano_str_new(data, size);
}

static void pano_write_file(PanoValue *args, int count, const char *name,
                            const char *mode) {
    if (count != 2) {
        pano_throw("%s() expects 2 arguments, got %d", name, count);
    }
    const char *path = pano_file_path(name, args[0]);
    if (args[1].tag != PANO_STR) {
        pano_throw("%s() expects a string", name);
    }
    FILE *handle = fopen(path, mode);
    if (handle == NULL) {
        pano_throw("cannot write '%s': %s", path, strerror(errno));
    }
    PanoObj *text = args[1].as.obj;
    if (text->len > 0) {
        fwrite(text->data, 1, text->len, handle);
    }
    fclose(handle);
}

static PanoValue pano_builtin_write_file(PanoValue *args, int count) {
    pano_write_file(args, count, "write_file", "wb");
    return pano_null_value();
}

static PanoValue pano_builtin_append_file(PanoValue *args, int count) {
    pano_write_file(args, count, "append_file", "ab");
    return pano_null_value();
}

static PanoValue pano_builtin_file_exists(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("file_exists() expects 1 argument, got %d", count);
    }
    const char *path = pano_file_path("file_exists", args[0]);
    FILE *handle = fopen(path, "rb");
    if (handle == NULL) {
        return pano_bool_value(0);
    }
    fclose(handle);
    return pano_bool_value(1);
}

static PanoValue pano_builtin_getenv(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("getenv() expects 1 argument, got %d", count);
    }
    if (args[0].tag != PANO_STR) {
        pano_throw("getenv() expects a string name");
    }
    const char *value = getenv(args[0].as.obj->data);
    if (value == NULL) {
        return pano_null_value();
    }
    return pano_str_from_c(value);
}

static PanoValue pano_builtin_getenv_or(PanoValue *args, int count) {
    if (count != 2) {
        pano_throw("getenv_or() expects 2 arguments, got %d", count);
    }
    if (args[0].tag != PANO_STR || args[1].tag != PANO_STR) {
        pano_throw("getenv_or() expects two string arguments");
    }
    const char *value = getenv(args[0].as.obj->data);
    if (value == NULL) {
        return args[1];
    }
    return pano_str_from_c(value);
}

static PanoValue pano_builtin_now(PanoValue *args, int count) {
    (void)args;
    if (count != 0) {
        pano_throw("now() expects no arguments");
    }
    struct timespec ts;
    if (clock_gettime(CLOCK_REALTIME, &ts) != 0) {
        pano_throw("now() failed: %s", strerror(errno));
    }
    return pano_float_value((double)ts.tv_sec + (double)ts.tv_nsec / 1e9);
}

static PanoValue pano_builtin_list_dir(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("list_dir() expects 1 argument, got %d", count);
    }
    const char *path = pano_file_path("list_dir", args[0]);
    DIR *dir = opendir(path);
    if (dir == NULL) {
        pano_throw("list_dir() failed: %s", strerror(errno));
    }
    PanoValue list = pano_list_new();
    struct dirent *entry;
    while ((entry = readdir(dir)) != NULL) {
        if (strcmp(entry->d_name, ".") == 0 ||
            strcmp(entry->d_name, "..") == 0) {
            continue;
        }
        pano_list_push(list.as.obj, pano_str_from_c(entry->d_name));
    }
    closedir(dir);
    return list;
}

static PanoValue pano_builtin_make_dir(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("make_dir() expects 1 argument, got %d", count);
    }
    const char *path = pano_file_path("make_dir", args[0]);
    size_t len = strlen(path);
    if (len == 0) {
        pano_throw("cannot create '': %s", strerror(ENOENT));
    }
    char *buf = (char *)pano_alloc(len + 1);
    memcpy(buf, path, len + 1);
    while (len > 1 && buf[len - 1] == '/') {
        buf[--len] = '\0';
    }
    for (char *p = buf + 1; *p != '\0'; p++) {
        if (*p == '/') {
            *p = '\0';
            if (mkdir(buf, 0777) != 0) {
                if (errno != EEXIST) {
                    pano_throw("cannot create '%s': %s", path, strerror(errno));
                }
                struct stat st;
                if (stat(buf, &st) != 0 || !S_ISDIR(st.st_mode)) {
                    pano_throw("cannot create '%s': %s", path, strerror(EEXIST));
                }
            }
            *p = '/';
        }
    }
    if (mkdir(buf, 0777) != 0) {
        if (errno != EEXIST) {
            pano_throw("cannot create '%s': %s", path, strerror(errno));
        }
        struct stat st;
        if (stat(buf, &st) != 0 || !S_ISDIR(st.st_mode)) {
            pano_throw("cannot create '%s': %s", path, strerror(EEXIST));
        }
    }
    return pano_null_value();
}

static pthread_mutex_t pano_mutex_table_lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_mutex_t **pano_mutexes = NULL;
static size_t pano_mutex_count = 0;
static size_t pano_mutex_cap = 0;

static PanoValue pano_builtin_mutex(PanoValue *args, int count) {
    (void)args;
    if (count != 0) {
        pano_throw("mutex() expects no arguments");
    }
    pthread_mutex_t *mtx = (pthread_mutex_t *)malloc(sizeof(pthread_mutex_t));
    if (mtx == NULL || pthread_mutex_init(mtx, NULL) != 0) {
        free(mtx);
        pano_throw("mutex() failed to initialize mutex");
    }
    pthread_mutex_lock(&pano_mutex_table_lock);
    if (pano_mutex_count == pano_mutex_cap) {
        size_t next_cap = pano_mutex_cap ? pano_mutex_cap * 2 : 16;
        pthread_mutex_t **next = (pthread_mutex_t **)realloc(
            pano_mutexes, sizeof(pthread_mutex_t *) * next_cap);
        if (next == NULL) {
            pthread_mutex_unlock(&pano_mutex_table_lock);
            pthread_mutex_destroy(mtx);
            free(mtx);
            pano_throw("mutex() is out of memory");
        }
        pano_mutexes = next;
        pano_mutex_cap = next_cap;
    }
    size_t id = pano_mutex_count++;
    pano_mutexes[id] = mtx;
    pthread_mutex_unlock(&pano_mutex_table_lock);
    PanoValue handle = pano_dict_new();
    pano_dict_set(handle.as.obj, pano_str_from_c("id"),
                 pano_int_value((int64_t)id));
    return handle;
}

static pthread_mutex_t *pano_get_mutex(PanoValue *args, int count,
                                       const char *name) {
    if (count != 1) {
        pano_throw("%s() expects 1 argument, got %d", name, count);
    }
    if (args[0].tag != PANO_DICT) {
        pano_throw("%s() expects a mutex", name);
    }
    PanoValue key = pano_str_from_c("id");
    if (!pano_dict_has(args[0].as.obj, key)) {
        pano_throw("%s() expects a mutex", name);
    }
    PanoValue id_val = pano_dict_get_c(args[0].as.obj, "id");
    if (id_val.tag != PANO_INT) {
        pano_throw("%s() received an unknown mutex", name);
    }
    pthread_mutex_t *mtx = NULL;
    pthread_mutex_lock(&pano_mutex_table_lock);
    if (id_val.as.i >= 0 && (size_t)id_val.as.i < pano_mutex_count) {
        mtx = pano_mutexes[id_val.as.i];
    }
    pthread_mutex_unlock(&pano_mutex_table_lock);
    if (mtx == NULL) {
        pano_throw("%s() received an unknown mutex", name);
    }
    return mtx;
}

static PanoValue pano_builtin_lock(PanoValue *args, int count) {
    pthread_mutex_lock(pano_get_mutex(args, count, "lock"));
    return pano_null_value();
}

static PanoValue pano_builtin_unlock(PanoValue *args, int count) {
    int rc = pthread_mutex_unlock(pano_get_mutex(args, count, "unlock"));
    if (rc != 0) {
        pano_throw("unlock() failed: %s", strerror(rc));
    }
    return pano_null_value();
}

static PanoValue pano_builtin_ord(PanoValue *args, int count) {
    if (count != 1 || args[0].tag != PANO_STR) {
        pano_throw("ord() expects a string");
    }
    PanoObj *text = args[0].as.obj;
    if (pano_utf8_count(text->data, text->len) != 1) {
        pano_throw("ord() expects a single character string");
    }
    unsigned char first = (unsigned char)text->data[0];
    if (first < 0x80) {
        return pano_int_value(first);
    }
    int extra = 0;
    unsigned int code = 0;
    if ((first & 0xE0) == 0xC0) {
        extra = 1;
        code = first & 0x1Fu;
    } else if ((first & 0xF0) == 0xE0) {
        extra = 2;
        code = first & 0x0Fu;
    } else if ((first & 0xF8) == 0xF0) {
        extra = 3;
        code = first & 0x07u;
    } else {
        pano_throw("ord() expects a single character string");
    }
    for (int index = 1; index <= extra; index++) {
        code = (code << 6) | ((unsigned char)text->data[index] & 0x3Fu);
    }
    return pano_int_value((int64_t)code);
}

static void pano_define_builtin(PanoEnv *env, const char *name,
                               PanoBuiltinFn fn) {
    pano_env_define(env, name, pano_make_builtin(name, fn), 0);
}

/* ------------------------------------------------------------------ */
/* The methods                                                         */
/* ------------------------------------------------------------------ */

static void pano_arity(const char *name, int count, int expected) {
    if (count != expected) {
        pano_throw("'%s' expects %d argument(s), got %d", name, expected, count);
    }
}

static void pano_check_str(const char *name, PanoValue value) {
    if (value.tag != PANO_STR) {
        pano_throw("'%s' expects a string argument", name);
    }
}

static void pano_check_int(const char *name, PanoValue value) {
    if (value.tag != PANO_INT) {
        pano_throw("'%s' expects an integer argument", name);
    }
}

static void pano_check_callable(PanoValue value) {
    if (value.tag != PANO_FUNC && value.tag != PANO_BUILTIN) {
        pano_throw("%s is not callable", pano_stringify(value));
    }
}

static PanoValue pano_method_call(PanoValue receiver, const char *method,
                                PanoValue *args, int count) {
    if (receiver.tag == PANO_STRUCT) {
        /* A method of a struct borrows the receiver: the mutation of a
         * field through `self` is seen by the caller. */
        PanoObj *object = receiver.as.obj;
        PanoEnv *closure = NULL;
        PanoFn fn = pano_find_struct_method(object->name, method, &closure);
        if (fn == NULL) {
            pano_throw("unknown method '%s' on %s", method, object->name);
        }
        PanoValue call_args[count + 1];
        call_args[0] = receiver;
        for (int index = 0; index < count; index++) {
            call_args[index + 1] = args[index];
        }
        return fn(closure, call_args, count + 1, pano_null_value());
    }
    if (receiver.tag == PANO_STR) {
        PanoObj *text = receiver.as.obj;

        switch (method[0]) {
        case 't':
            if (strcmp(method, "trim") == 0) {
                pano_arity(method, count, 0);
                size_t start = 0;
                size_t end = text->len;
                while (start < end && isspace((unsigned char)text->data[start])) {
                    start++;
                }
                while (end > start && isspace((unsigned char)text->data[end - 1])) {
                    end--;
                }
                return pano_str_new(text->data + start, end - start);
            }
            break;
        case 'l':
            if (strcmp(method, "lower") == 0) {
                pano_arity(method, count, 0);
                char *out = (char *)pano_alloc(text->len + 1);
                for (size_t index = 0; index < text->len; index++) {
                    out[index] = (char)tolower((unsigned char)text->data[index]);
                }
                out[text->len] = '\0';
                return pano_str_new(out, text->len);
            }
            if (strcmp(method, "len") == 0) {
                pano_arity(method, count, 0);
                return pano_int_value((int64_t)pano_utf8_count(text->data,
                                                             text->len));
            }
            break;
        case 'u':
            if (strcmp(method, "upper") == 0) {
                pano_arity(method, count, 0);
                char *out = (char *)pano_alloc(text->len + 1);
                for (size_t index = 0; index < text->len; index++) {
                    out[index] = (char)toupper((unsigned char)text->data[index]);
                }
                out[text->len] = '\0';
                return pano_str_new(out, text->len);
            }
            break;
        case 's':
            if (strcmp(method, "split") == 0) {
                pano_arity(method, count, 1);
                pano_check_str(method, args[0]);
                PanoObj *separator = args[0].as.obj;
                if (separator->len == 0) {
                    pano_throw("'split' expects a non-empty separator");
                }
                PanoValue result = pano_list_new();
                size_t start = 0;
                for (size_t index = 0; index + separator->len <= text->len; index++) {
                    if (memcmp(text->data + index, separator->data,
                               separator->len) == 0) {
                        pano_list_push(result.as.obj,
                                      pano_str_new(text->data + start, index - start));
                        start = index + separator->len;
                        index += separator->len - 1;
                    }
                }
                pano_list_push(result.as.obj,
                              pano_str_new(text->data + start, text->len - start));
                return result;
            }
            if (strcmp(method, "starts_with") == 0) {
                pano_arity(method, count, 1);
                pano_check_str(method, args[0]);
                PanoObj *prefix = args[0].as.obj;
                if (prefix->len > text->len) {
                    return pano_bool_value(0);
                }
                return pano_bool_value(memcmp(text->data, prefix->data,
                                             prefix->len) == 0);
            }
            if (strcmp(method, "slice") == 0) {
                pano_arity(method, count, 2);
                pano_check_int(method, args[0]);
                pano_check_int(method, args[1]);
                return pano_slice(receiver, args[0], args[1], pano_null_value());
            }
            break;
        case 'c':
            if (strcmp(method, "contains") == 0) {
                pano_arity(method, count, 1);
                pano_check_str(method, args[0]);
                PanoObj *needle = args[0].as.obj;
                if (needle->len == 0) {
                    return pano_bool_value(1);
                }
                for (size_t index = 0; index + needle->len <= text->len; index++) {
                    if (memcmp(text->data + index, needle->data, needle->len) == 0) {
                        return pano_bool_value(1);
                    }
                }
                return pano_bool_value(0);
            }
            break;
        case 'e':
            if (strcmp(method, "ends_with") == 0) {
                pano_arity(method, count, 1);
                pano_check_str(method, args[0]);
                PanoObj *suffix = args[0].as.obj;
                if (suffix->len > text->len) {
                    return pano_bool_value(0);
                }
                return pano_bool_value(memcmp(text->data + text->len - suffix->len,
                                             suffix->data, suffix->len) == 0);
            }
            break;
        case 'r':
            if (strcmp(method, "replace") == 0) {
                pano_arity(method, count, 2);
                pano_check_str(method, args[0]);
                pano_check_str(method, args[1]);
                PanoObj *needle = args[0].as.obj;
                PanoValue result = pano_str_new("", 0);
                size_t start = 0;
                if (needle->len == 0) {
                    result = pano_str_concat(result, args[1]);
                    size_t byte = 0;
                    while (byte < text->len) {
                        size_t end = byte + 1;
                        while (end < text->len &&
                               ((unsigned char)text->data[end] & 0xC0) == 0x80) {
                            end++;
                        }
                        result = pano_str_concat(result,
                            pano_str_new(text->data + byte, end - byte));
                        result = pano_str_concat(result, args[1]);
                        byte = end;
                    }
                    return result;
                }
                for (size_t index = 0; index + needle->len <= text->len; index++) {
                    if (memcmp(text->data + index, needle->data, needle->len) == 0) {
                        result = pano_str_concat(result,
                            pano_str_new(text->data + start, index - start));
                        result = pano_str_concat(result, args[1]);
                        start = index + needle->len;
                        index += needle->len - 1;
                    }
                }
                result = pano_str_concat(result,
                    pano_str_new(text->data + start, text->len - start));
                return result;
            }
            if (strcmp(method, "repeat") == 0) {
                pano_arity(method, count, 1);
                pano_check_int(method, args[0]);
                return pano_str_repeat(receiver, args[0].as.i);
            }
            break;
        case 'i':
            if (strcmp(method, "index_of") == 0) {
                if (count != 1 && count != 2) {
                    pano_throw("'index_of' expects 1 or 2 argument(s), got %d",
                              count);
                }
                pano_check_str(method, args[0]);
                PanoObj *needle = args[0].as.obj;
                int64_t start_char = 0;
                if (count == 2) {
                    pano_check_int(method, args[1]);
                    if (args[1].as.i > 0) {
                        start_char = args[1].as.i;
                    }
                }
                size_t text_chars = pano_utf8_count(text->data, text->len);
                if ((size_t)start_char > text_chars) {
                    return pano_int_value(-1);
                }
                size_t start_byte =
                    pano_utf8_byte_at(text->data, text->len, start_char);
                if (needle->len == 0) {
                    return pano_int_value(start_char);
                }
                for (size_t index = start_byte;
                     index + needle->len <= text->len; index++) {
                    if (memcmp(text->data + index, needle->data,
                               needle->len) == 0) {
                        return pano_int_value(
                            (int64_t)pano_utf8_count(text->data, index));
                    }
                }
                return pano_int_value(-1);
            }
            break;
        default:
            break;
        }
        pano_throw("unknown method '%s' on string", method);
    }
    if (receiver.tag == PANO_LIST) {
        PanoObj *list = receiver.as.obj;

        switch (method[0]) {
        case 'p':
            if (strcmp(method, "push") == 0) {
                pano_arity(method, count, 1);
                pano_list_push(list, args[0]);
                return pano_null_value();
            }
            if (strcmp(method, "pop") == 0) {
                pano_arity(method, count, 0);
                if (list->count == 0) {
                    pano_throw("'pop' on an empty list");
                }
                PanoValue item = list->items[list->count - 1];
                list->count--;
                return item;
            }
            break;
        case 's':
            if (strcmp(method, "shift") == 0) {
                pano_arity(method, count, 0);
                if (list->count == 0) {
                    pano_throw("'shift' on an empty list");
                }
                PanoValue item = list->items[0];
                for (size_t index = 1; index < list->count; index++) {
                    list->items[index - 1] = list->items[index];
                }
                list->count--;
                return item;
            }
            if (strcmp(method, "slice") == 0) {
                pano_arity(method, count, 2);
                pano_check_int(method, args[0]);
                pano_check_int(method, args[1]);
                return pano_slice(receiver, args[0], args[1], pano_null_value());
            }
            if (strcmp(method, "sort") == 0) {
                if (count > 1) {
                    pano_throw("'sort' expects 0 or 1 argument(s), got %d",
                              count);
                }
                if (count == 0) {
                    int numbers = 0;
                    int strings = 0;
                    for (size_t index = 0; index < list->count; index++) {
                        PanoValue item = list->items[index];
                        if (item.tag == PANO_STR) {
                            strings++;
                        } else if (item.tag == PANO_INT || item.tag == PANO_FLOAT) {
                            numbers++;
                        } else {
                            pano_throw("cannot sort list with mixed types");
                        }
                    }
                    if (numbers && strings) {
                        pano_throw("cannot sort list with mixed types");
                    }
                    for (size_t index = 1; index < list->count; index++) {
                        PanoValue item = list->items[index];
                        size_t at = index;
                        while (at > 0 && pano_truthy(pano_compare(list->items[at - 1],
                                                               item, 2))) {
                            list->items[at] = list->items[at - 1];
                            at--;
                        }
                        list->items[at] = item;
                    }
                    return pano_null_value();
                }
                pano_check_callable(args[0]);
                int sort_line = pano_error_line;
                int sort_col = pano_error_col;
                for (size_t index = 1; index < list->count; index++) {
                    PanoValue item = list->items[index];
                    size_t at = index;
                    while (at > 0) {
                        PanoValue call_args[2];
                        call_args[0] = list->items[at - 1];
                        call_args[1] = item;
                        PanoValue answer = pano_call(args[0], call_args, 2,
                                                   pano_null_value());
                        if (answer.tag != PANO_INT && answer.tag != PANO_FLOAT) {
                            pano_at(sort_line, sort_col);
                            pano_throw("'sort' expects a number from the comparator");
                        }
                        if (pano_as_double(answer) <= 0) {
                            break;
                        }
                        list->items[at] = list->items[at - 1];
                        at--;
                    }
                    list->items[at] = item;
                }
                return pano_null_value();
            }
            if (strcmp(method, "sort_by") == 0) {
                pano_arity(method, count, 1);
                pano_check_callable(args[0]);
                size_t total = list->count;
                if (total == 0) {
                    return pano_null_value();
                }
                PanoValue *keys = (PanoValue *)pano_alloc(sizeof(PanoValue) * total);
                int numbers = 0;
                int strings = 0;
                int by_line = pano_error_line;
                int by_col = pano_error_col;
                for (size_t index = 0; index < total; index++) {
                    PanoValue call_args[1];
                    call_args[0] = list->items[index];
                    PanoValue key = pano_call(args[0], call_args, 1,
                                            pano_null_value());
                    keys[index] = key;
                    if (key.tag == PANO_STR) {
                        strings++;
                    } else if (key.tag == PANO_INT || key.tag == PANO_FLOAT) {
                        numbers++;
                    } else {
                        pano_at(by_line, by_col);
                        pano_throw("cannot sort list with mixed types");
                    }
                }
                if (numbers && strings) {
                    pano_at(by_line, by_col);
                    pano_throw("cannot sort list with mixed types");
                }
                for (size_t index = 1; index < total; index++) {
                    PanoValue item = list->items[index];
                    PanoValue key = keys[index];
                    size_t at = index;
                    while (at > 0 && pano_truthy(pano_compare(keys[at - 1], key, 2))) {
                        list->items[at] = list->items[at - 1];
                        keys[at] = keys[at - 1];
                        at--;
                    }
                    list->items[at] = item;
                    keys[at] = key;
                }
                return pano_null_value();
            }
            if (strcmp(method, "splice") == 0) {
                pano_arity(method, count, 2);
                pano_check_int(method, args[0]);
                pano_check_int(method, args[1]);
                int64_t start = args[0].as.i;
                int64_t amount = args[1].as.i;
                if (start < 0) {
                    start = (int64_t)list->count + start;
                    if (start < 0) {
                        start = 0;
                    }
                }
                if (start > (int64_t)list->count) {
                    start = (int64_t)list->count;
                }
                if (amount < 0) {
                    amount = 0;
                }
                if (start + amount > (int64_t)list->count) {
                    amount = (int64_t)list->count - start;
                }
                PanoValue removed = pano_list_new();
                for (int64_t index = 0; index < amount; index++) {
                    pano_list_push(removed.as.obj, list->items[start + index]);
                }
                for (size_t index = (size_t)(start + amount); index < list->count;
                     index++) {
                    list->items[index - (size_t)amount] = list->items[index];
                }
                list->count -= (size_t)amount;
                return removed;
            }
            break;
        case 'l':
            if (strcmp(method, "len") == 0) {
                pano_arity(method, count, 0);
                return pano_int_value((int64_t)list->count);
            }
            break;
        case 'j':
            if (strcmp(method, "join") == 0) {
                pano_arity(method, count, 1);
                pano_check_str(method, args[0]);
                PanoObj *separator = args[0].as.obj;
                PanoValue result = pano_str_new("", 0);
                for (size_t index = 0; index < list->count; index++) {
                    if (index) {
                        result = pano_str_concat(result, args[0]);
                    }
                    result = pano_str_concat(result,
                        pano_str_from_c(pano_stringify(list->items[index])));
                }
                (void)separator;
                return result;
            }
            break;
        case 'c':
            if (strcmp(method, "contains") == 0) {
                pano_arity(method, count, 1);
                for (size_t index = 0; index < list->count; index++) {
                    if (pano_values_equal(list->items[index], args[0])) {
                        return pano_bool_value(1);
                    }
                }
                return pano_bool_value(0);
            }
            break;
        case 'r':
            if (strcmp(method, "reverse") == 0) {
                pano_arity(method, count, 0);
                PanoValue result = pano_list_new();
                for (size_t index = list->count; index > 0; index--) {
                    pano_list_push(result.as.obj, list->items[index - 1]);
                }
                return result;
            }
            if (strcmp(method, "reduce") == 0) {
                pano_arity(method, count, 2);
                pano_check_callable(args[1]);
                PanoValue acc = args[0];
                for (size_t index = 0; index < list->count; index++) {
                    PanoValue call_args[2];
                    call_args[0] = acc;
                    call_args[1] = list->items[index];
                    acc = pano_call(args[1], call_args, 2, pano_null_value());
                }
                return acc;
            }
            break;
        case 'm':
            if (strcmp(method, "map") == 0) {
                pano_arity(method, count, 1);
                pano_check_callable(args[0]);
                PanoValue result = pano_list_new();
                pano_list_reserve(result.as.obj, list->count);
                for (size_t index = 0; index < list->count; index++) {
                    PanoValue call_args[1];
                    call_args[0] = list->items[index];
                    pano_list_push(result.as.obj,
                                  pano_call(args[0], call_args, 1,
                                           pano_null_value()));
                }
                return result;
            }
            break;
        case 'f':
            if (strcmp(method, "filter") == 0) {
                pano_arity(method, count, 1);
                pano_check_callable(args[0]);
                PanoValue result = pano_list_new();
                for (size_t index = 0; index < list->count; index++) {
                    PanoValue call_args[1];
                    call_args[0] = list->items[index];
                    PanoValue answer = pano_call(args[0], call_args, 1,
                                               pano_null_value());
                    if (pano_truthy(answer)) {
                        pano_list_push(result.as.obj, list->items[index]);
                    }
                }
                return result;
            }
            if (strcmp(method, "find") == 0) {
                pano_arity(method, count, 1);
                pano_check_callable(args[0]);
                for (size_t index = 0; index < list->count; index++) {
                    PanoValue call_args[1];
                    call_args[0] = list->items[index];
                    PanoValue answer = pano_call(args[0], call_args, 1,
                                               pano_null_value());
                    if (pano_truthy(answer)) {
                        return list->items[index];
                    }
                }
                return pano_null_value();
            }
            break;
        case 'a':
            if (strcmp(method, "any") == 0) {
                pano_arity(method, count, 1);
                pano_check_callable(args[0]);
                for (size_t index = 0; index < list->count; index++) {
                    PanoValue call_args[1];
                    call_args[0] = list->items[index];
                    PanoValue answer = pano_call(args[0], call_args, 1,
                                               pano_null_value());
                    if (pano_truthy(answer)) {
                        return pano_bool_value(1);
                    }
                }
                return pano_bool_value(0);
            }
            if (strcmp(method, "all") == 0) {
                pano_arity(method, count, 1);
                pano_check_callable(args[0]);
                for (size_t index = 0; index < list->count; index++) {
                    PanoValue call_args[1];
                    call_args[0] = list->items[index];
                    PanoValue answer = pano_call(args[0], call_args, 1,
                                               pano_null_value());
                    if (!pano_truthy(answer)) {
                        return pano_bool_value(0);
                    }
                }
                return pano_bool_value(1);
            }
            break;
        case 'e':
            if (strcmp(method, "each") == 0) {
                pano_arity(method, count, 1);
                pano_check_callable(args[0]);
                for (size_t index = 0; index < list->count; index++) {
                    PanoValue call_args[1];
                    call_args[0] = list->items[index];
                    pano_call(args[0], call_args, 1, pano_null_value());
                }
                return pano_null_value();
            }
            break;
        case 'i':
            if (strcmp(method, "insert") == 0) {
                pano_arity(method, count, 2);
                pano_check_int(method, args[0]);
                int64_t index = args[0].as.i;
                if (index < 0) {
                    index = (int64_t)list->count + index;
                    if (index < 0) {
                        index = 0;
                    }
                }
                if (index > (int64_t)list->count) {
                    index = (int64_t)list->count;
                }
                pano_list_push(list, pano_null_value());
                for (size_t at = list->count - 1; at > (size_t)index; at--) {
                    list->items[at] = list->items[at - 1];
                }
                list->items[index] = args[1];
                return pano_null_value();
            }
            break;
        default:
            break;
        }
        pano_throw("unknown method '%s' on list", method);
    }
    if (receiver.tag == PANO_DICT) {
        PanoObj *dict = receiver.as.obj;
        PanoValue custom = pano_dict_get_c(dict, method);
        if (custom.tag == PANO_FUNC || custom.tag == PANO_BUILTIN) {
            if (custom.tag == PANO_FUNC && custom.as.obj->is_method) {
                PanoValue call_args[count + 1];
                call_args[0] = receiver;
                for (int index = 0; index < count; index++) {
                    call_args[index + 1] = args[index];
                }
                return pano_call(custom, call_args, count + 1, pano_null_value());
            }
            return pano_call(custom, args, count, pano_null_value());
        }

        switch (method[0]) {
        case 'l':
            if (strcmp(method, "len") == 0) {
                pano_arity(method, count, 0);
                return pano_int_value((int64_t)dict->count);
            }
            break;
        case 'h':
            if (strcmp(method, "has") == 0) {
                pano_arity(method, count, 1);
                return pano_bool_value(pano_dict_has(dict, args[0]));
            }
            break;
        case 'g':
            if (strcmp(method, "get") == 0) {
                pano_arity(method, count, 1);
                return pano_dict_get(dict, args[0]);
            }
            break;
        case 's':
            if (strcmp(method, "set") == 0) {
                pano_arity(method, count, 2);
                pano_dict_set(dict, args[0], args[1]);
                return receiver;
            }
            break;
        case 'u':
            if (strcmp(method, "update") == 0) {
                pano_arity(method, count, 1);
                if (args[0].tag != PANO_DICT) {
                    pano_throw("update() expects a dict");
                }
                PanoObj *other = args[0].as.obj;
                for (size_t index = 0; index < other->count; index++) {
                    pano_dict_set(dict, other->keys[index], other->values[index]);
                }
                return receiver;
            }
            break;
        case 'k':
            if (strcmp(method, "keys") == 0) {
                pano_arity(method, count, 0);
                PanoValue result = pano_list_new();
                for (size_t index = 0; index < dict->count; index++) {
                    pano_list_push(result.as.obj, dict->keys[index]);
                }
                return result;
            }
            break;
        case 'v':
            if (strcmp(method, "values") == 0) {
                pano_arity(method, count, 0);
                PanoValue result = pano_list_new();
                for (size_t index = 0; index < dict->count; index++) {
                    pano_list_push(result.as.obj, dict->values[index]);
                }
                return result;
            }
            break;
        case 'i':
            if (strcmp(method, "items") == 0) {
                pano_arity(method, count, 0);
                PanoValue result = pano_list_new();
                pano_list_reserve(result.as.obj, dict->count);
                for (size_t index = 0; index < dict->count; index++) {
                    PanoValue pair = pano_list_new();
                    pano_list_push(pair.as.obj, dict->keys[index]);
                    pano_list_push(pair.as.obj, dict->values[index]);
                    pano_list_push(result.as.obj, pair);
                }
                return result;
            }
            break;
        case 'r':
            if (strcmp(method, "remove") == 0) {
                pano_arity(method, count, 1);
                pano_dict_remove(dict, args[0]);
                return pano_null_value();
            }
            break;
        default:
            break;
        }
        pano_throw("unknown method '%s' on dict", method);
    }
    if (receiver.tag == PANO_SET) {
        PanoObj *set = receiver.as.obj;

        switch (method[0]) {
        case 'l':
            if (strcmp(method, "len") == 0) {
                pano_arity(method, count, 0);
                return pano_int_value((int64_t)set->count);
            }
            break;
        case 'a':
            if (strcmp(method, "add") == 0) {
                pano_arity(method, count, 1);
                pano_set_add(set, args[0]);
                return receiver;
            }
            break;
        case 'r':
            if (strcmp(method, "remove") == 0) {
                pano_arity(method, count, 1);
                pano_set_remove(set, args[0]);
                return pano_null_value();
            }
            break;
        case 'c':
            if (strcmp(method, "contains") == 0) {
                pano_arity(method, count, 1);
                pano_check_key(args[0]);
                return pano_bool_value(pano_set_find(set, args[0]) >= 0);
            }
            break;
        case 'v':
            if (strcmp(method, "values") == 0) {
                pano_arity(method, count, 0);
                return pano_set_values(set);
            }
            break;
        case 'u':

        case 'i':

        case 'd':
            if (strcmp(method, "union") == 0 ||
                strcmp(method, "intersection") == 0 ||
                strcmp(method, "difference") == 0) {
                pano_arity(method, count, 1);
                if (args[0].tag != PANO_SET) {
                    pano_throw("%s() expects a set", method);
                }
                PanoObj *other = args[0].as.obj;
                if (strcmp(method, "union") == 0) {
                    return pano_set_union(set, other);
                }
                if (strcmp(method, "intersection") == 0) {
                    return pano_set_intersection(set, other);
                }
                return pano_set_difference(set, other);
            }
            break;
        default:
            break;
        }
        pano_throw("unknown method '%s' on set", method);
    }
    if (receiver.tag == PANO_SECRET) {
        if (strcmp(method, "reveal") == 0) {
            pano_arity(method, count, 0);
            return receiver.as.obj->secret;
        }
        pano_throw("unknown method '%s' on secret", method);
    }
    pano_throw("'%s' is not a method on %s", method, pano_type_name(receiver));
    return pano_null_value();
}

/* ------------------------------------------------------------------ */
/* The binding of the arguments                                        */
/* ------------------------------------------------------------------ */

static void pano_bind_one(PanoEnv *env, PanoValue *slots,
                          const PanoParam *param, PanoValue value) {
    /* The arguments of a call are copied, because a struct is a value
     * type.  The receiver of a method is borrowed, and it is not
     * copied. */
    if (!param->borrowed) {
        value = pano_copy_value(value);
    }
    if (slots != NULL && param->slot >= 0) {
        slots[param->slot] = value;
        return;
    }
    pano_env_set(env, param->name, value, 1);
}

/* The slow path of the binding of the arguments.  It is not inlined
   into the program, because the program has its own path for the calls
   that are plain, and the slow path would take the room of the frame. */
#if defined(__GNUC__)
__attribute__((noinline))
#endif
static void pano_bind_parameters(PanoEnv *env, const char *name,
                                const PanoParam *params, int count,
                                PanoValue *args, int argc, PanoValue kwargs,
                                PanoValue *slots) {
    int positional = 0;
    const PanoParam *vararg = NULL;
    const PanoParam *kwarg = NULL;
    for (int index = 0; index < count; index++) {
        if (params[index].kind == 0) {
            positional++;
        } else if (params[index].kind == 1) {
            vararg = &params[index];
        } else if (params[index].kind == 2) {
            kwarg = &params[index];
        }
    }
    if (argc > positional && vararg == NULL) {
        pano_throw("function '%s' expects %d argument(s), got %d", name,
                  positional, argc);
    }
    int position = 0;
    for (int index = 0; index < count; index++) {
        const PanoParam *param = &params[index];
        if (param->kind == 1) {
            PanoValue list = pano_list_new();
            for (int item = positional; item < argc; item++) {
                pano_list_push(list.as.obj, args[item]);
            }
            pano_bind_one(env, slots, param, list);
            continue;
        }
        if (param->kind == 2) {
            PanoValue dict = pano_dict_new();
            if (kwargs.tag == PANO_DICT) {
                PanoObj *given = kwargs.as.obj;
                for (size_t item = 0; item < given->count; item++) {
                    int known = 0;
                    for (int other = 0; other < count; other++) {
                        if (params[other].kind == 2) {
                            continue;
                        }
                        if (pano_values_equal(given->keys[item],
                                             pano_str_from_c(params[other].name))) {
                            known = 1;
                            break;
                        }
                    }
                    if (!known) {
                        pano_dict_set(dict.as.obj, given->keys[item],
                                     given->values[item]);
                    }
                }
            }
            pano_bind_one(env, slots, param, dict);
            continue;
        }
        PanoValue value;
        int given = 0;
        if (param->kind == 0 && position < argc) {
            /* A name that is given twice is a failure of the call: once
             * as a positional argument and once as a keyword. */
            if (kwargs.tag == PANO_DICT) {
                PanoObj *dict = kwargs.as.obj;
                PanoValue key = pano_str_from_c(param->name);
                if (pano_dict_has(dict, key)) {
                    pano_throw("function '%s' got multiple values for argument "
                              "'%s'", name, param->name);
                }
            }
            value = args[position];
            given = 1;
            position++;
        } else if (kwargs.tag == PANO_DICT) {
            PanoObj *dict = kwargs.as.obj;
            PanoValue key = pano_str_from_c(param->name);
            if (pano_dict_has(dict, key)) {
                value = pano_dict_get(dict, key);
                given = 1;
            }
        }
        if (given) {
            pano_bind_one(env, slots, param, value);
            continue;
        }
        if (param->has_default) {
            pano_bind_one(env, slots, param, param->default_code(env, NULL, 0,
                                                                pano_null_value()));
            continue;
        }
        pano_throw("function '%s' missing required argument '%s'", name,
                  param->name);
    }
    if (kwarg == NULL && kwargs.tag == PANO_DICT) {
        /* A keyword the function does not have is a failure of the call.
         * The name in the message is the smallest one, like the machine. */
        PanoObj *dict = kwargs.as.obj;
        const char *smallest = NULL;
        for (size_t item = 0; item < dict->count; item++) {
            PanoValue key = dict->keys[item];
            int known = 0;
            if (key.tag != PANO_STR) {
                continue;
            }
            for (int other = 0; other < count; other++) {
                if (params[other].kind == 2) {
                    continue;
                }
                if (strcmp(key.as.obj->data, params[other].name) == 0) {
                    known = 1;
                    break;
                }
            }
            if (known) {
                continue;
            }
            if (smallest == NULL || strcmp(key.as.obj->data, smallest) < 0) {
                smallest = key.as.obj->data;
            }
        }
        if (smallest != NULL) {
            pano_throw("function '%s' got an unexpected keyword argument '%s'",
                      name, smallest);
        }
    }
}

/* ------------------------------------------------------------------ */
/* The calls                                                           */
/* ------------------------------------------------------------------ */

static PanoValue pano_call(PanoValue callee, PanoValue *args, int count,
                          PanoValue kwargs) {
    if (callee.tag == PANO_FUNC) {
        PanoObj *object = callee.as.obj;
        PanoEnv *env = object->closure;
        if (object->needs_env) {
            env = pano_env_new(env);
        }
        return object->fn(env, args, count, kwargs);
    }
    if (callee.tag == PANO_BUILTIN) {
        if (kwargs.tag == PANO_DICT && kwargs.as.obj->count > 0) {
            pano_throw("builtin '%s' does not accept keyword arguments",
                      callee.as.obj->name);
        }
        return callee.as.obj->builtin(args, count);
    }
    pano_throw("%s is not callable", pano_stringify(callee));
    return pano_null_value();
}

static PanoIter pano_iter_new(PanoValue value) {
    PanoIter iter;
    iter.count = 0;
    iter.at = 0;
    iter.is_string = 0;
    iter.text = NULL;
    iter.items = NULL;
    iter.is_object = 0;
    iter.object = value;
    if (value.tag == PANO_LIST) {
        iter.items = value.as.obj->items;
        iter.count = value.as.obj->count;
    } else if (value.tag == PANO_SET) {
        iter.items = value.as.obj->items;
        iter.count = value.as.obj->count;
    } else if (value.tag == PANO_DICT) {
        iter.items = value.as.obj->keys;
        iter.count = value.as.obj->count;
    } else if (value.tag == PANO_STR) {
        iter.is_string = 1;
        iter.text = value.as.obj;
        iter.count = value.as.obj->len;
    } else if (value.tag == PANO_STRUCT) {
        /* A value of a struct is an iterator when it has a `next`
           method: the method answers with an option, a `some` is the
           next item and a `none` is the end of the sequence. */
        PanoObj *object = value.as.obj;
        if (pano_find_struct_method(object->name, "next", NULL) == NULL) {
            pano_throw("value is not iterable");
        }
        iter.is_object = 1;
    } else {
        pano_throw("value is not iterable");
    }
    return iter;
}

static int pano_iter_next(PanoIter *iter, PanoValue *out) {
    if (iter->is_object) {
        PanoValue step = pano_method_call(iter->object, "next", NULL, 0);
        if (step.tag != PANO_DICT) {
            pano_throw("the 'next' method has to answer with an option");
        }
        if (pano_dict_has(step.as.obj, pano_str_from_c("some"))) {
            *out = pano_dict_get_c(step.as.obj, "some");
            return 1;
        }
        return 0;
    }
    if (iter->at >= iter->count) {
        return 0;
    }
    if (iter->is_string) {
        size_t start = iter->at;
        size_t end = start + 1;
        while (end < iter->count &&
               ((unsigned char)iter->text->data[end] & 0xC0) == 0x80) {
            end++;
        }
        *out = pano_str_new(iter->text->data + start, end - start);
        iter->at = end;
        return 1;
    } else {
        *out = iter->items[iter->at];
        iter->at++;
    }
    return 1;
}

/* ------------------------------------------------------------------ */
/* The tasks and the groups                                            */
/* ------------------------------------------------------------------ */

/* A task is the record of a `spawn`: its thread, its answer, its failure
   and the flag of a `cancel`.  A group is the record of a `scope`: the
   tasks that were spawned while the group was open.  A task of the group
   is joined before the scope ends, and the first failure of a child is
   the failure of the scope. */

typedef struct PanoTask {
    int id;
    pthread_t thread;
    _Atomic int started;
    _Atomic int done;
    _Atomic int cancelled;
    int has_error;
    PanoValue error;
    PanoValue result;
    PanoValue function;
    struct PanoGroup *group;
} PanoTask;

typedef struct PanoGroup {
    PanoTask **items;
    int count;
    int size;
    struct PanoGroup *previous;
} PanoGroup;

#define PANO_MAX_TASKS 4096

static PanoTask *pano_task_registry[PANO_MAX_TASKS];
static int pano_task_count = 0;
static pthread_mutex_t pano_task_lock = PTHREAD_MUTEX_INITIALIZER;
static _Thread_local PanoGroup *pano_current_group = NULL;
static _Thread_local PanoTask *pano_current_task = NULL;

static PanoTask *pano_task_new(PanoValue function) {
    PanoTask *task = (PanoTask *)pano_alloc(sizeof(PanoTask));
    task->id = 0;
    task->started = 0;
    task->done = 0;
    task->cancelled = 0;
    task->has_error = 0;
    task->error = pano_null_value();
    task->result = pano_null_value();
    task->function = function;
    task->group = pano_current_group;
    return task;
}

/* The task is registered in the registry of the program and, while a
   group is open, in the group of the scope.  The two lists are guarded:
   the program joins a task while another task is still running, and a
   task of the group may spawn a task of its own. */
static int pano_task_register(PanoTask *task) {
    pthread_mutex_lock(&pano_task_lock);
    if (pano_task_count >= PANO_MAX_TASKS) {
        pthread_mutex_unlock(&pano_task_lock);
        return 0;
    }
    pano_task_registry[pano_task_count++] = task;
    task->id = pano_task_count - 1;
    if (task->group != NULL) {
        if (task->group->count >= task->group->size) {
            int size = task->group->size * 2;
            PanoTask **items;
            if (size == 0) {
                size = 4;
            }
            items = (PanoTask **)pano_alloc(sizeof(PanoTask *) * size);
            if (task->group->count > 0) {
                memcpy(items, task->group->items,
                       sizeof(PanoTask *) * task->group->count);
            }
            task->group->items = items;
            task->group->size = size;
        }
        task->group->items[task->group->count++] = task;
    }
    pthread_mutex_unlock(&pano_task_lock);
    return 1;
}

/* Whether a task of the program is still running.  The memory of the
   program is not freed while a task runs, because the task still uses
   the values of the program. */
static int pano_task_running(void) {
    int index;
    int running = 0;
    pthread_mutex_lock(&pano_task_lock);
    for (index = 0; index < pano_task_count; index++) {
        PanoTask *task = pano_task_registry[index];
        if (task->started && !task->done) {
            running = 1;
            break;
        }
    }
    pthread_mutex_unlock(&pano_task_lock);
    return running;
}

static PanoTask *pano_task_lookup(PanoValue handle) {
    int number;
    if (handle.tag != PANO_DICT) {
        return NULL;
    }
    {
        PanoValue id = pano_dict_get_c(handle.as.obj, "id");
        if (id.tag != PANO_INT) {
            return NULL;
        }
        number = (int)id.as.i;
    }
    pthread_mutex_lock(&pano_task_lock);
    if (number < 0 || number >= pano_task_count) {
        pthread_mutex_unlock(&pano_task_lock);
        return NULL;
    }
    {
        PanoTask *task = pano_task_registry[number];
        pthread_mutex_unlock(&pano_task_lock);
        return task;
    }
}

/* The body of a task runs on a thread of its own.  An error of the body
   is an error of the task: the place of the failure is kept, and the task
   that joins it sees the failure instead of an answer. */
static void *pano_task_thread(void *data) {
    PanoTask *task = (PanoTask *)data;
    PanoHandler handler;
    handler.kind = 0;
    handler.env = NULL;
    handler.prev = NULL;
    pano_current_task = task;
    pano_current_group = task->group;
    pano_arena_init_thread();
    if (setjmp(handler.buf) == 0) {
        pano_handler = &handler;
        task->result = pano_call(task->function, NULL, 0, pano_null_value());
        pano_handler = handler.prev;
    } else {
        task->has_error = 1;
        task->error = pano_str_from_c(pano_error_message);
    }
    /* The values of the task move to the list of the ended tasks before
       the task says that it is done, so the task that joins it never
       sees a value that is gone. */
    pano_arena_migrate();
    task->done = 1;
    return NULL;
}

static PanoValue pano_builtin_spawn(PanoValue *args, int count) {
    PanoTask *task;
    if (count != 1) {
        pano_throw("spawn() expects 1 argument");
    }
    if (args[0].tag != PANO_FUNC) {
        pano_throw("spawn() expects a function");
    }
    task = pano_task_new(args[0]);
    if (!pano_task_register(task)) {
        pano_throw("too many tasks");
    }
    task->started = 1;
    if (pthread_create(&task->thread, NULL, pano_task_thread, task) != 0) {
        task->started = 0;
        task->done = 1;
        pano_throw("cannot start a task");
    }
    {
        PanoValue handle = pano_dict_new();
        pano_dict_set(handle.as.obj, pano_str_from_c("id"),
                     pano_int_value(task->id));
        return handle;
    }
}

static PanoTask *pano_task_handle(PanoValue *args, int count, const char *name) {
    if (count != 1) {
        pano_throw("%s() expects 1 argument", name);
    }
    {
        PanoTask *task = pano_task_lookup(args[0]);
        if (task == NULL) {
            pano_throw("%s() expects a task handle", name);
        }
        return task;
    }
}

static void pano_task_join(PanoTask *task) {
    if (task->started && pthread_equal(task->thread, pthread_self()) == 0) {
        pthread_join(task->thread, NULL);
        task->started = 0;
    }
}

static PanoValue pano_builtin_task_join(PanoValue *args, int count) {
    PanoTask *task = pano_task_handle(args, count, "task_join");
    pano_task_join(task);
    if (task->has_error) {
        pano_throw("%s", task->error.as.obj->data);
    }
    return task->result;
}

static PanoValue pano_builtin_task_done(PanoValue *args, int count) {
    PanoTask *task = pano_task_handle(args, count, "task_done");
    return pano_bool_value(task->done);
}

static PanoValue pano_builtin_cancel(PanoValue *args, int count) {
    PanoTask *task = pano_task_handle(args, count, "cancel");
    task->cancelled = 1;
    return pano_null_value();
}

static PanoValue pano_builtin_task_cancelled(PanoValue *args, int count) {
    if (count == 0) {
        return pano_bool_value(pano_current_task != NULL &&
                              pano_current_task->cancelled);
    }
    if (count != 1) {
        pano_throw("task_cancelled() expects no argument or a task handle");
    }
    {
        PanoTask *task = pano_task_lookup(args[0]);
        if (task == NULL) {
            pano_throw("task_cancelled() expects a task handle");
        }
        return pano_bool_value(task->cancelled);
    }
}

static PanoValue pano_builtin_sleep(PanoValue *args, int count) {
    double seconds;
    struct timespec request;
    if (count != 1) {
        pano_throw("sleep() expects 1 argument");
    }
    if (args[0].tag == PANO_INT) {
        seconds = (double)args[0].as.i;
    } else if (args[0].tag == PANO_FLOAT) {
        seconds = args[0].as.f;
    } else {
        pano_throw("sleep() expects a number of seconds");
    }
    if (seconds < 0) {
        pano_throw("sleep() expects a non-negative number");
    }
    request.tv_sec = (time_t)seconds;
    request.tv_nsec = (long)((seconds - (double)request.tv_sec) * 1000000000.0);
    nanosleep(&request, NULL);
    return pano_null_value();
}

/* The scope of the program.  The group is opened before the body runs
   and closed after it: every task of the group is joined, and the first
   failure of a child is raised when the body has no failure of its own. */
static PanoGroup *pano_scope_enter(void) {
    PanoGroup *group = (PanoGroup *)pano_alloc(sizeof(PanoGroup));
    group->items = NULL;
    group->count = 0;
    group->size = 0;
    group->previous = pano_current_group;
    pano_current_group = group;
    return group;
}

static void pano_scope_exit(PanoPending *pending) {
    PanoGroup *group = pano_current_group;
    PanoTask **tasks;
    int count;
    int index;
    const char *error = NULL;
    if (group == NULL) {
        pano_throw("'scope' without an open group");
    }
    pano_current_group = group->previous;
    /* The tasks of the group are copied before they are joined: a task of
       the group may spawn a task of its own, and the list of the group
       grows while the group is closed. */
    pthread_mutex_lock(&pano_task_lock);
    count = group->count;
    tasks = (PanoTask **)pano_alloc(sizeof(PanoTask *) * (count > 0 ? count : 1));
    if (count > 0) {
        memcpy(tasks, group->items, sizeof(PanoTask *) * count);
    }
    pthread_mutex_unlock(&pano_task_lock);
    for (index = 0; index < count; index++) {
        PanoTask *task = tasks[index];
        pano_task_join(task);
        if (error == NULL && task->has_error) {
            error = task->error.as.obj->data;
        }
    }
    if (error != NULL && !pending->has) {
        pano_throw("%s", error);
    }
}

/* ------------------------------------------------------------------ */
/* The entry point of the generated program                             */
/* ------------------------------------------------------------------ */

static PanoValue pano_module_code(PanoEnv *globals);

/* ---------------------------------------------------------------- */
/* the string builtins, as functions of the same methods             */
/* ---------------------------------------------------------------- */

static PanoValue pano_builtin_index_of(PanoValue *args, int count) {
    pano_arity("index_of", count, 2);
    return pano_method_call(args[0], "index_of", &args[1], 1);
}

static PanoValue pano_builtin_starts_with(PanoValue *args, int count) {
    pano_arity("starts_with", count, 2);
    return pano_method_call(args[0], "starts_with", &args[1], 1);
}

static PanoValue pano_builtin_ends_with(PanoValue *args, int count) {
    pano_arity("ends_with", count, 2);
    return pano_method_call(args[0], "ends_with", &args[1], 1);
}

static PanoValue pano_builtin_trim(PanoValue *args, int count) {
    pano_arity("trim", count, 1);
    return pano_method_call(args[0], "trim", args + 1, 0);
}

static PanoValue pano_builtin_lower(PanoValue *args, int count) {
    pano_arity("lower", count, 1);
    return pano_method_call(args[0], "lower", args + 1, 0);
}

static PanoValue pano_builtin_upper(PanoValue *args, int count) {
    pano_arity("upper", count, 1);
    return pano_method_call(args[0], "upper", args + 1, 0);
}

static PanoValue pano_builtin_replace(PanoValue *args, int count) {
    pano_arity("replace", count, 3);
    return pano_method_call(args[0], "replace", &args[1], 2);
}

static PanoValue pano_builtin_split(PanoValue *args, int count) {
    if (count != 2 && count != 3) {
        pano_throw("split() expects 2 or 3 arguments");
    }
    if (count == 2) {
        return pano_method_call(args[0], "split", &args[1], 1);
    }
    pano_check_str("split", args[0]);
    pano_check_str("split", args[1]);
    if (args[2].tag != PANO_INT) {
        pano_throw("split() expects limit as int");
    }
    PanoObj *text = args[0].as.obj;
    PanoObj *separator = args[1].as.obj;
    int64_t limit = args[2].as.i;
    if (separator->len == 0) {
        pano_throw("'split' expects a non-empty separator");
    }
    PanoValue result = pano_list_new();
    if (limit <= 0) {
        return result;
    }
    size_t start = 0;
    int64_t splits = 0;
    for (size_t index = 0;
         splits < limit - 1 && index + separator->len <= text->len;
         index++) {
        if (memcmp(text->data + index, separator->data, separator->len) == 0) {
            pano_list_push(result.as.obj,
                          pano_str_new(text->data + start, index - start));
            start = index + separator->len;
            index += separator->len - 1;
            splits++;
        }
    }
    pano_list_push(result.as.obj,
                  pano_str_new(text->data + start, text->len - start));
    return result;
}

static PanoValue pano_builtin___method(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("__method() expects 1 argument");
    }
    if (args[0].tag != PANO_FUNC) {
        pano_throw("__method() expects a function");
    }
    args[0].as.obj->is_method = 1;
    return args[0];
}

static PanoValue pano_builtin_substring(PanoValue *args, int count) {
    if (count != 2 && count != 3) {
        pano_throw("substring() expects 2 or 3 arguments");
    }
    pano_check_str("substring", args[0]);
    pano_check_int("substring", args[1]);
    if (count == 3) {
        pano_check_int("substring", args[2]);
        return pano_slice(args[0], args[1], args[2], pano_null_value());
    }
    return pano_slice(args[0], args[1], pano_null_value(), pano_null_value());
}

static PanoValue pano_builtin_join(PanoValue *args, int count) {
    pano_arity("join", count, 2);
    if (args[0].tag != PANO_LIST) {
        pano_throw("join() expects a list");
    }
    pano_check_str("join", args[1]);
    PanoObj *list = args[0].as.obj;
    PanoObj *separator = args[1].as.obj;
    size_t total = 0;
    for (size_t index = 0; index < list->count; index++) {
        total += strlen(pano_stringify(list->items[index]));
        if (index > 0) {
            total += separator->len;
        }
    }
    char *data = (char *)pano_alloc(total + 1);
    size_t at = 0;
    for (size_t index = 0; index < list->count; index++) {
        if (index > 0) {
            memcpy(data + at, separator->data, separator->len);
            at += separator->len;
        }
        const char *piece = pano_stringify(list->items[index]);
        size_t len = strlen(piece);
        memcpy(data + at, piece, len);
        at += len;
    }
    data[at] = '\0';
    return pano_str_from_c(data);
}

/* ---------------------------------------------------------------- */
/* exit, input and args: what a command-line program needs           */
/* ---------------------------------------------------------------- */

static int pano_program_argc = 0;
static char **pano_program_argv = NULL;

static PanoValue pano_builtin_exit(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("exit() expects 1 argument, got %d", count);
    }
    if (args[0].tag != PANO_INT) {
        pano_throw("exit() expects an integer code");
    }
    fflush(stdout);
    fflush(stderr);
    exit((int)args[0].as.i);
    return pano_null_value();
}

static PanoValue pano_builtin_input(PanoValue *args, int count) {
    if (count > 1) {
        pano_throw("input() expects an optional prompt");
    }
    if (count == 1) {
        fputs(pano_stringify(args[0]), stdout);
        fflush(stdout);
    }
    size_t capacity = 64;
    size_t len = 0;
    char *buffer = (char *)malloc(capacity);
    if (buffer == NULL) {
        pano_throw("input() is out of memory");
    }
    int ch = EOF;
    int any = 0;
    while ((ch = fgetc(stdin)) != EOF) {
        any = 1;
        if (ch == '\n') {
            break;
        }
        if (len + 1 >= capacity) {
            capacity *= 2;
            char *bigger = (char *)realloc(buffer, capacity);
            if (bigger == NULL) {
                free(buffer);
                pano_throw("input() is out of memory");
            }
            buffer = bigger;
        }
        buffer[len++] = (char)ch;
    }
    if (!any && ch == EOF) {
        free(buffer);
        pano_throw("input() reached the end of the input");
    }
    if (len > 0 && buffer[len - 1] == '\r') {
        len--;
    }
    buffer[len] = '\0';
    PanoValue result = pano_str_from_c(buffer);
    free(buffer);
    return result;
}

static PanoValue pano_builtin_args(PanoValue *args, int count) {
    (void)args;
    if (count != 0) {
        pano_throw("args() expects no arguments");
    }
    PanoValue result = pano_list_new();
    for (int index = 1; index < pano_program_argc; index++) {
        pano_list_push(result.as.obj, pano_str_from_c(pano_program_argv[index]));
    }
    return result;
}

/* ------------------------------------------------------------------ */
/* UTF-8, native bytes, and typed error builtins                       */
/* ------------------------------------------------------------------ */

static int pano_valid_utf8(const unsigned char *data, size_t len) {
    size_t i = 0;
    while (i < len) {
        unsigned char c = data[i];
        if (c < 0x80) {
            i += 1;
        } else if (c >= 0xC2 && c <= 0xDF) {
            if (i + 1 >= len || (data[i + 1] & 0xC0) != 0x80) {
                return 0;
            }
            i += 2;
        } else if (c >= 0xE0 && c <= 0xEF) {
            if (i + 2 >= len) {
                return 0;
            }
            unsigned char c1 = data[i + 1];
            unsigned char c2 = data[i + 2];
            if ((c1 & 0xC0) != 0x80 || (c2 & 0xC0) != 0x80) {
                return 0;
            }
            if ((c == 0xE0 && c1 < 0xA0) || (c == 0xED && c1 >= 0xA0)) {
                return 0;
            }
            i += 3;
        } else if (c >= 0xF0 && c <= 0xF4) {
            if (i + 3 >= len) {
                return 0;
            }
            unsigned char c1 = data[i + 1];
            unsigned char c2 = data[i + 2];
            unsigned char c3 = data[i + 3];
            if ((c1 & 0xC0) != 0x80 || (c2 & 0xC0) != 0x80 ||
                (c3 & 0xC0) != 0x80) {
                return 0;
            }
            if ((c == 0xF0 && c1 < 0x90) || (c == 0xF4 && c1 >= 0x90)) {
                return 0;
            }
            i += 4;
        } else {
            return 0;
        }
    }
    return 1;
}

static PanoValue pano_latin1_to_utf8(const unsigned char *data, size_t len) {
    char *out = (char *)pano_alloc(len * 2 + 1);
    size_t at = 0;
    for (size_t i = 0; i < len; i++) {
        unsigned char b = data[i];
        if (b < 0x80) {
            out[at++] = (char)b;
        } else {
            out[at++] = (char)(0xC0 | (b >> 6));
            out[at++] = (char)(0x80 | (b & 0x3F));
        }
    }
    out[at] = '\0';
    PanoObj *object = pano_new_obj(PANO_STR);
    object->len = at;
    object->data = out;
    return pano_obj_value(object);
}

static PanoValue pano_builtin_utf8_bytes(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("utf8_bytes() expects 1 argument, got %d", count);
    }
    if (args[0].tag != PANO_STR) {
        pano_throw("utf8_bytes() expects a string");
    }
    PanoObj *text = args[0].as.obj;
    PanoValue result = pano_list_new();
    pano_list_reserve(result.as.obj, text->len);
    for (size_t index = 0; index < text->len; index++) {
        pano_list_push(result.as.obj,
                      pano_int_value((unsigned char)text->data[index]));
    }
    return result;
}

static PanoValue pano_builtin_utf8_string(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("utf8_string() expects 1 argument, got %d", count);
    }
    if (args[0].tag == PANO_STR) {
        PanoObj *text = args[0].as.obj;
        if (pano_valid_utf8((const unsigned char *)text->data, text->len)) {
            return pano_str_new(text->data, text->len);
        }
        return pano_latin1_to_utf8((const unsigned char *)text->data, text->len);
    }
    if (args[0].tag == PANO_LIST) {
        PanoObj *list = args[0].as.obj;
        unsigned char *buf =
            (unsigned char *)pano_alloc(list->count ? list->count : 1);
        for (size_t index = 0; index < list->count; index++) {
            PanoValue item = list->items[index];
            if (item.tag != PANO_INT) {
                pano_throw("utf8_string() expects a list of byte values");
            }
            if (item.as.i < 0 || item.as.i > 255) {
                pano_throw("utf8_string() expects byte values between 0 and 255");
            }
            buf[index] = (unsigned char)item.as.i;
        }
        if (pano_valid_utf8(buf, list->count)) {
            return pano_str_new((const char *)buf, list->count);
        }
        return pano_latin1_to_utf8(buf, list->count);
    }
    pano_throw("utf8_string() expects a string or a list of bytes");
    return pano_null_value();
}

static PanoValue pano_builtin_bytes_from_list(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("bytes_from_list() expects 1 argument(s), got %d", count);
    }
    if (args[0].tag != PANO_LIST) {
        pano_throw("bytes_from_list() expects a list of byte values");
    }
    PanoObj *list = args[0].as.obj;
    unsigned char *buf =
        (unsigned char *)pano_alloc(list->count ? list->count : 1);
    for (size_t index = 0; index < list->count; index++) {
        PanoValue item = list->items[index];
        if (item.tag != PANO_INT || item.as.i < 0 || item.as.i > 255) {
            pano_throw("bytes_from_list() expects integers 0..255");
        }
        buf[index] = (unsigned char)item.as.i;
    }
    return pano_bytes_view((char *)buf, list->count);
}

static PanoValue pano_builtin_bytes_to_list(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("bytes_to_list() expects 1 argument(s), got %d", count);
    }
    if (args[0].tag != PANO_BYTES) {
        pano_throw("bytes_to_list() expects a bytes value");
    }
    PanoObj *bytes = args[0].as.obj;
    PanoValue result = pano_list_new();
    pano_list_reserve(result.as.obj, bytes->len);
    for (size_t index = 0; index < bytes->len; index++) {
        pano_list_push(result.as.obj,
                      pano_int_value((unsigned char)bytes->data[index]));
    }
    return result;
}

static PanoValue pano_builtin_bytes_len(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("bytes_len() expects 1 argument(s), got %d", count);
    }
    if (args[0].tag != PANO_BYTES) {
        pano_throw("bytes_len() expects a bytes value");
    }
    return pano_int_value((int64_t)args[0].as.obj->len);
}

static PanoValue pano_builtin_bytes_concat(PanoValue *args, int count) {
    if (count != 2) {
        pano_throw("bytes_concat() expects 2 argument(s), got %d", count);
    }
    if (args[0].tag != PANO_BYTES || args[1].tag != PANO_BYTES) {
        pano_throw("bytes_concat() expects a bytes value");
    }
    return pano_bytes_concat(args[0], args[1]);
}

static PanoValue pano_builtin_bytes_slice(PanoValue *args, int count) {
    if (count != 3) {
        pano_throw("bytes_slice() expects 3 arguments, got %d", count);
    }
    if (args[0].tag != PANO_LIST && args[0].tag != PANO_BYTES) {
        pano_throw("bytes_slice() expects bytes or a list of bytes");
    }
    if (args[1].tag != PANO_INT) {
        pano_throw("bytes_slice() expects an integer start");
    }
    if (args[2].tag != PANO_INT) {
        pano_throw("bytes_slice() expects an integer end");
    }
    int64_t start = args[1].as.i;
    int64_t end = args[2].as.i;
    if (start < 0 || end < start) {
        pano_throw("bytes_slice() expects a start before the end");
    }
    size_t length = (args[0].tag == PANO_BYTES)
        ? args[0].as.obj->len
        : args[0].as.obj->count;
    if ((size_t)end > length) {
        end = (int64_t)length;
    }
    if ((size_t)start > length) {
        start = (int64_t)length;
    }
    if (args[0].tag == PANO_BYTES) {
        PanoObj *bytes = args[0].as.obj;
        return pano_bytes_view(bytes->data + start, (size_t)(end - start));
    }
    PanoObj *list = args[0].as.obj;
    PanoValue result = pano_list_new();
    size_t out_len = (size_t)(end - start);
    pano_list_reserve(result.as.obj, out_len);
    for (int64_t index = start; index < end; index++) {
        pano_list_push(result.as.obj, list->items[index]);
    }
    return result;
}

static PanoValue pano_builtin_bytes_append(PanoValue *args, int count) {
    if (count != 2) {
        pano_throw("bytes_append() expects 2 arguments, got %d", count);
    }
    if (args[0].tag != PANO_LIST || args[1].tag != PANO_LIST) {
        pano_throw("bytes_append() expects a list of bytes");
    }
    PanoObj *target = args[0].as.obj;
    PanoObj *payload = args[1].as.obj;
    for (size_t index = 0; index < payload->count; index++) {
        PanoValue item = payload->items[index];
        if (item.tag != PANO_INT) {
            pano_throw("bytes_append() expects a list of bytes");
        }
        if (item.as.i < 0 || item.as.i > 255) {
            pano_throw("bytes_append() expects bytes between 0 and 255");
        }
        pano_list_push(target, item);
    }
    return pano_int_value((int64_t)payload->count);
}

static PanoValue pano_builtin_fail_with(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("fail_with() expects 1 argument(s), got %d", count);
    }
    if (args[0].tag != PANO_STR) {
        pano_throw("fail_with() expects a string");
    }
    return pano_error_new(args[0], pano_str_new("", 0));
}

static PanoValue pano_builtin_fail_with_message(PanoValue *args, int count) {
    if (count != 2) {
        pano_throw("fail_with_message() expects 2 argument(s), got %d", count);
    }
    if (args[0].tag != PANO_STR || args[1].tag != PANO_STR) {
        pano_throw("fail_with_message() expects a string");
    }
    return pano_error_new(args[0], args[1]);
}

static PanoValue pano_builtin_error_code(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("error_code() expects 1 argument(s), got %d", count);
    }
    if (args[0].tag != PANO_ERROR) {
        pano_throw("error_code() expects an error value");
    }
    return args[0].as.obj->err_code;
}

static PanoValue pano_builtin_error_message(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("error_message() expects 1 argument(s), got %d", count);
    }
    if (args[0].tag != PANO_ERROR) {
        pano_throw("error_message() expects an error value");
    }
    return args[0].as.obj->err_msg;
}

static PanoValue pano_builtin_is_error(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("is_error() expects 1 argument(s), got %d", count);
    }
    return pano_bool_value(args[0].tag == PANO_ERROR);
}

/* ---- hex / base64 / base64url / timing_safe_equal / url_encode/decode ---- */

static int pano_hex_nibble(unsigned char ch) {
    if (ch >= '0' && ch <= '9') return (int)(ch - '0');
    if (ch >= 'a' && ch <= 'f') return (int)(ch - 'a' + 10);
    if (ch >= 'A' && ch <= 'F') return (int)(ch - 'A' + 10);
    return -1;
}

static unsigned char *pano_extract_raw_bytes(PanoValue value, const char *name,
                                            size_t *out_len) {
    if (value.tag == PANO_STR) {
        *out_len = value.as.obj->len;
        return (unsigned char *)value.as.obj->data;
    }
    if (value.tag == PANO_BYTES) {
        *out_len = value.as.obj->len;
        return (unsigned char *)value.as.obj->data;
    }
    if (value.tag == PANO_LIST) {
        PanoObj *list = value.as.obj;
        unsigned char *buf = (unsigned char *)pano_alloc(list->count ? list->count : 1);
        for (size_t i = 0; i < list->count; i++) {
            PanoValue item = list->items[i];
            if (item.tag != PANO_INT) {
                pano_throw("%s expects a list of byte values", name);
            }
            if (item.as.i < 0 || item.as.i > 255) {
                pano_throw("%s expects byte values between 0 and 255", name);
            }
            buf[i] = (unsigned char)item.as.i;
        }
        *out_len = list->count;
        return buf;
    }
    pano_throw("%s expects a string, bytes or a list of bytes", name);
    return NULL;
}

static PanoValue pano_builtin_hex_encode(PanoValue *args, int count) {
    static const char HEX[] = "0123456789abcdef";
    if (count != 1) {
        pano_throw("hex_encode() expects 1 argument(s), got %d", count);
    }
    size_t len = 0;
    unsigned char *raw = pano_extract_raw_bytes(args[0], "hex_encode", &len);
    char *out = (char *)pano_alloc(len * 2 + 1);
    for (size_t i = 0; i < len; i++) {
        out[i * 2] = HEX[(raw[i] >> 4) & 0x0F];
        out[i * 2 + 1] = HEX[raw[i] & 0x0F];
    }
    out[len * 2] = '\0';
    return pano_str_new(out, len * 2);
}

static PanoValue pano_builtin_hex_decode(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("hex_decode() expects 1 argument(s), got %d", count);
    }
    if (args[0].tag != PANO_STR) {
        pano_throw("hex_decode() expects a string");
    }
    const char *src = args[0].as.obj->data;
    size_t len = args[0].as.obj->len;
    PanoValue list = pano_list_new();
    int pending = -1;
    for (size_t i = 0; i < len; i++) {
        unsigned char ch = (unsigned char)src[i];
        if (ch == ' ' || ch == '\t' || ch == '\r' || ch == '\n') continue;
        int v = pano_hex_nibble(ch);
        if (v < 0) {
            pano_throw("hex_decode() failed: non-hexadecimal number found");
        }
        if (pending < 0) {
            pending = v;
        } else {
            pano_list_push(list.as.obj, pano_int_value((pending << 4) | v));
            pending = -1;
        }
    }
    if (pending >= 0) {
        pano_throw("hex_decode() failed: odd number of hexadecimal digits");
    }
    return list;
}

static PanoValue pano_b64_encode_impl(const unsigned char *raw, size_t len,
                                    const char *alpha, int pad) {
    size_t cap = ((len + 2) / 3) * 4 + 1;
    char *out = (char *)pano_alloc(cap);
    size_t pos = 0;
    size_t i = 0;
    while (i < len) {
        unsigned int a = raw[i++];
        int has_b = i < len;
        unsigned int b = has_b ? raw[i++] : 0;
        int has_c = i < len;
        unsigned int c = has_c ? raw[i++] : 0;
        unsigned int triple = (a << 16) | (b << 8) | c;
        out[pos++] = alpha[(triple >> 18) & 63];
        out[pos++] = alpha[(triple >> 12) & 63];
        if (has_b) {
            out[pos++] = alpha[(triple >> 6) & 63];
        } else if (pad) {
            out[pos++] = '=';
        }
        if (has_c) {
            out[pos++] = alpha[triple & 63];
        } else if (pad) {
            out[pos++] = '=';
        }
    }
    out[pos] = '\0';
    return pano_str_new(out, pos);
}

static int pano_b64_val(unsigned char ch, int urlsafe) {
    if (ch >= 'A' && ch <= 'Z') return (int)(ch - 'A');
    if (ch >= 'a' && ch <= 'z') return (int)(ch - 'a' + 26);
    if (ch >= '0' && ch <= '9') return (int)(ch - '0' + 52);
    if (urlsafe) {
        if (ch == '-') return 62;
        if (ch == '_') return 63;
    } else {
        if (ch == '+') return 62;
        if (ch == '/') return 63;
    }
    return -1;
}

static PanoValue pano_b64_decode_impl(const char *src, size_t len, int urlsafe,
                                    const char *name) {
    PanoValue list = pano_list_new();
    int vals[4];
    int n = 0;
    for (size_t i = 0; i < len; i++) {
        unsigned char ch = (unsigned char)src[i];
        if (ch == '=' || ch == ' ' || ch == '\t' || ch == '\r' || ch == '\n') {
            continue;
        }
        int v = pano_b64_val(ch, urlsafe);
        if (v < 0) {
            pano_throw("%s() failed: invalid base64 character", name);
        }
        vals[n++] = v;
        if (n == 4) {
            pano_list_push(list.as.obj, pano_int_value((vals[0] << 2) | (vals[1] >> 4)));
            pano_list_push(list.as.obj, pano_int_value(((vals[1] & 15) << 4) | (vals[2] >> 2)));
            pano_list_push(list.as.obj, pano_int_value(((vals[2] & 3) << 6) | vals[3]));
            n = 0;
        }
    }
    if (n == 1) {
        pano_throw("%s() failed: invalid base64 length", name);
    } else if (n == 2) {
        pano_list_push(list.as.obj, pano_int_value((vals[0] << 2) | (vals[1] >> 4)));
    } else if (n == 3) {
        pano_list_push(list.as.obj, pano_int_value((vals[0] << 2) | (vals[1] >> 4)));
        pano_list_push(list.as.obj, pano_int_value(((vals[1] & 15) << 4) | (vals[2] >> 2)));
    }
    return list;
}

static PanoValue pano_builtin_base64_encode(PanoValue *args, int count) {
    static const char ALPHA[] =
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    if (count != 1) {
        pano_throw("base64_encode() expects 1 argument, got %d", count);
    }
    size_t len = 0;
    unsigned char *raw = pano_extract_raw_bytes(args[0], "base64_encode()", &len);
    return pano_b64_encode_impl(raw, len, ALPHA, 1);
}

static PanoValue pano_builtin_base64_decode(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("base64_decode() expects 1 argument, got %d", count);
    }
    if (args[0].tag != PANO_STR) {
        pano_throw("base64_decode() expects a string");
    }
    return pano_b64_decode_impl(args[0].as.obj->data, args[0].as.obj->len,
                               0, "base64_decode");
}

static PanoValue pano_builtin_base64url_encode(PanoValue *args, int count) {
    static const char ALPHA[] =
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
    if (count != 1) {
        pano_throw("base64url_encode() expects 1 argument(s), got %d", count);
    }
    size_t len = 0;
    unsigned char *raw = pano_extract_raw_bytes(args[0], "base64url_encode", &len);
    return pano_b64_encode_impl(raw, len, ALPHA, 0);
}

static PanoValue pano_builtin_base64url_decode(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("base64url_decode() expects 1 argument(s), got %d", count);
    }
    if (args[0].tag != PANO_STR) {
        pano_throw("base64url_decode() expects a string");
    }
    return pano_b64_decode_impl(args[0].as.obj->data, args[0].as.obj->len,
                               1, "base64url_decode");
}

static PanoValue pano_builtin_timing_safe_equal(PanoValue *args, int count) {
    if (count != 2) {
        pano_throw("timing_safe_equal() expects 2 argument(s), got %d", count);
    }
    if (args[0].tag != PANO_STR || args[1].tag != PANO_STR) {
        pano_throw("timing_safe_equal() expects strings");
    }
    const unsigned char *a = (const unsigned char *)args[0].as.obj->data;
    const unsigned char *b = (const unsigned char *)args[1].as.obj->data;
    size_t la = args[0].as.obj->len;
    size_t lb = args[1].as.obj->len;
    volatile unsigned char diff = (unsigned char)(la != lb ? 1 : 0);
    size_t n = la < lb ? la : lb;
    for (size_t i = 0; i < n; i++) {
        diff |= (unsigned char)(a[i] ^ b[i]);
    }
    return pano_bool_value(diff == 0);
}

static PanoValue pano_builtin_url_encode(PanoValue *args, int count) {
    static const char HEX[] = "0123456789ABCDEF";
    if (count != 1) {
        pano_throw("url_encode() expects 1 argument, got %d", count);
    }
    if (args[0].tag != PANO_STR) {
        pano_throw("url_encode() expects a string");
    }
    const unsigned char *src = (const unsigned char *)args[0].as.obj->data;
    size_t len = args[0].as.obj->len;
    char *out = (char *)pano_alloc(len * 3 + 1);
    size_t pos = 0;
    for (size_t i = 0; i < len; i++) {
        unsigned char ch = src[i];
        int unreserved = ((ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z')
                          || (ch >= '0' && ch <= '9')
                          || ch == '-' || ch == '_' || ch == '.' || ch == '~');
        if (unreserved) {
            out[pos++] = (char)ch;
        } else {
            out[pos++] = '%';
            out[pos++] = HEX[(ch >> 4) & 0x0F];
            out[pos++] = HEX[ch & 0x0F];
        }
    }
    out[pos] = '\0';
    return pano_str_new(out, pos);
}

static PanoValue pano_builtin_url_decode(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("url_decode() expects 1 argument, got %d", count);
    }
    if (args[0].tag != PANO_STR) {
        pano_throw("url_decode() expects a string");
    }
    const unsigned char *src = (const unsigned char *)args[0].as.obj->data;
    size_t len = args[0].as.obj->len;
    char *out = (char *)pano_alloc(len + 1);
    size_t pos = 0;
    for (size_t i = 0; i < len; i++) {
        if (src[i] == '%' && i + 2 < len) {
            int hi = pano_hex_nibble(src[i + 1]);
            int lo = pano_hex_nibble(src[i + 2]);
            if (hi >= 0 && lo >= 0) {
                out[pos++] = (char)((hi << 4) | lo);
                i += 2;
                continue;
            }
        }
        out[pos++] = (char)src[i];
    }
    out[pos] = '\0';
    return pano_str_new(out, pos);
}

/* ---- json_parse / json_stringify ---- */

typedef struct PanoJsonReader {
    const char *src;
    size_t len;
    size_t pos;
} PanoJsonReader;

static void pano_json_ws(PanoJsonReader *r) {
    while (r->pos < r->len) {
        char ch = r->src[r->pos];
        if (ch == ' ' || ch == '\t' || ch == '\r' || ch == '\n') {
            r->pos++;
        } else {
            break;
        }
    }
}

static unsigned int pano_json_hex4(PanoJsonReader *r) {
    if (r->pos + 4 > r->len) {
        pano_throw("json_parse() failed: truncated unicode escape");
    }
    unsigned int code = 0;
    for (int i = 0; i < 4; i++) {
        int v = pano_hex_nibble((unsigned char)r->src[r->pos++]);
        if (v < 0) {
            pano_throw("json_parse() failed: invalid unicode escape");
        }
        code = (code << 4) | (unsigned int)v;
    }
    return code;
}

typedef struct PanoJsonBuf {
    char *data;
    size_t len;
    size_t cap;
} PanoJsonBuf;

static void pano_jbuf_write(PanoJsonBuf *buf, const char *src, size_t n) {
    if (buf->len + n + 1 > buf->cap) {
        size_t next = buf->cap ? buf->cap * 2 : 64;
        while (next < buf->len + n + 1) next *= 2;
        char *fresh = (char *)pano_alloc(next);
        if (buf->data && buf->len) memcpy(fresh, buf->data, buf->len);
        buf->data = fresh;
        buf->cap = next;
    }
    memcpy(buf->data + buf->len, src, n);
    buf->len += n;
    buf->data[buf->len] = '\0';
}

static void pano_buf_append_utf8(PanoJsonBuf *buf, unsigned int cp) {
    char tmp[4];
    if (cp <= 0x7F) {
        tmp[0] = (char)cp;
        pano_jbuf_write(buf, tmp, 1);
    } else if (cp <= 0x7FF) {
        tmp[0] = (char)(0xC0 | (cp >> 6));
        tmp[1] = (char)(0x80 | (cp & 0x3F));
        pano_jbuf_write(buf, tmp, 2);
    } else if (cp <= 0xFFFF) {
        tmp[0] = (char)(0xE0 | (cp >> 12));
        tmp[1] = (char)(0x80 | ((cp >> 6) & 0x3F));
        tmp[2] = (char)(0x80 | (cp & 0x3F));
        pano_jbuf_write(buf, tmp, 3);
    } else if (cp <= 0x10FFFF) {
        tmp[0] = (char)(0xF0 | (cp >> 18));
        tmp[1] = (char)(0x80 | ((cp >> 12) & 0x3F));
        tmp[2] = (char)(0x80 | ((cp >> 6) & 0x3F));
        tmp[3] = (char)(0x80 | (cp & 0x3F));
        pano_jbuf_write(buf, tmp, 4);
    }
}

static PanoValue pano_json_read_string(PanoJsonReader *r) {
    if (r->pos >= r->len || r->src[r->pos] != '"') {
        pano_throw("json_parse() failed: expected string");
    }
    r->pos++;
    PanoJsonBuf buf = {NULL, 0, 0};
    while (r->pos < r->len) {
        unsigned char ch = (unsigned char)r->src[r->pos++];
        if (ch == '"') {
            PanoValue out = pano_str_new(buf.data ? buf.data : "", buf.len);
            return out;
        }
        if (ch < 0x20) {
            pano_throw("json_parse() failed: invalid control character in string");
        }
        if (ch == '\\') {
            if (r->pos >= r->len) {
                pano_throw("json_parse() failed: unterminated escape");
            }
            char esc = r->src[r->pos++];
            switch (esc) {
            case '"':  pano_jbuf_write(&buf, "\"", 1); break;
            case '\\': pano_jbuf_write(&buf, "\\", 1); break;
            case '/':  pano_jbuf_write(&buf, "/", 1); break;
            case 'b':  pano_jbuf_write(&buf, "\b", 1); break;
            case 'f':  pano_jbuf_write(&buf, "\f", 1); break;
            case 'n':  pano_jbuf_write(&buf, "\n", 1); break;
            case 'r':  pano_jbuf_write(&buf, "\r", 1); break;
            case 't':  pano_jbuf_write(&buf, "\t", 1); break;
            case 'u': {
                unsigned int cp = pano_json_hex4(r);
                if (cp >= 0xD800 && cp <= 0xDBFF) {
                    if (r->pos + 2 <= r->len && r->src[r->pos] == '\\'
                            && r->src[r->pos + 1] == 'u') {
                        r->pos += 2;
                        unsigned int lo = pano_json_hex4(r);
                        if (lo >= 0xDC00 && lo <= 0xDFFF) {
                            cp = 0x10000 + (((cp - 0xD800) << 10) | (lo - 0xDC00));
                        }
                    }
                }
                pano_buf_append_utf8(&buf, cp);
                break;
            }
            default:
                pano_throw("json_parse() failed: invalid escape sequence");
            }
        } else {
            pano_jbuf_write(&buf, (const char *)&ch, 1);
        }
    }
    pano_throw("json_parse() failed: unterminated string");
    return pano_null_value();
}

static PanoValue pano_json_read_value(PanoJsonReader *r, int depth) {
    if (depth > 512) {
        pano_throw("json_parse() failed: nesting too deep");
    }
    pano_json_ws(r);
    if (r->pos >= r->len) {
        pano_throw("json_parse() failed: unexpected end of JSON input");
    }
    char ch = r->src[r->pos];
    if (ch == '"') {
        return pano_json_read_string(r);
    }
    if (ch == '{') {
        r->pos++;
        PanoValue dict = pano_dict_new();
        pano_json_ws(r);
        if (r->pos < r->len && r->src[r->pos] == '}') {
            r->pos++;
            return dict;
        }
        for (;;) {
            pano_json_ws(r);
            PanoValue key = pano_json_read_string(r);
            pano_json_ws(r);
            if (r->pos >= r->len || r->src[r->pos] != ':') {
                pano_throw("json_parse() failed: expected ':' in object");
            }
            r->pos++;
            PanoValue val = pano_json_read_value(r, depth + 1);
            pano_dict_set(dict.as.obj, key, val);
            pano_json_ws(r);
            if (r->pos < r->len && r->src[r->pos] == ',') {
                r->pos++;
                continue;
            }
            if (r->pos < r->len && r->src[r->pos] == '}') {
                r->pos++;
                return dict;
            }
            pano_throw("json_parse() failed: expected ',' or '}' in object");
        }
    }
    if (ch == '[') {
        r->pos++;
        PanoValue list = pano_list_new();
        pano_json_ws(r);
        if (r->pos < r->len && r->src[r->pos] == ']') {
            r->pos++;
            return list;
        }
        for (;;) {
            PanoValue val = pano_json_read_value(r, depth + 1);
            pano_list_push(list.as.obj, val);
            pano_json_ws(r);
            if (r->pos < r->len && r->src[r->pos] == ',') {
                r->pos++;
                continue;
            }
            if (r->pos < r->len && r->src[r->pos] == ']') {
                r->pos++;
                return list;
            }
            pano_throw("json_parse() failed: expected ',' or ']' in array");
        }
    }
    if (ch == 't' && r->pos + 4 <= r->len && memcmp(r->src + r->pos, "true", 4) == 0) {
        r->pos += 4;
        return pano_bool_value(1);
    }
    if (ch == 'f' && r->pos + 5 <= r->len && memcmp(r->src + r->pos, "false", 5) == 0) {
        r->pos += 5;
        return pano_bool_value(0);
    }
    if (ch == 'n' && r->pos + 4 <= r->len && memcmp(r->src + r->pos, "null", 4) == 0) {
        r->pos += 4;
        return pano_null_value();
    }
    if (ch == '-' || (ch >= '0' && ch <= '9')) {
        size_t start = r->pos;
        if (ch == '-') r->pos++;
        if (r->pos >= r->len || !(r->src[r->pos] >= '0' && r->src[r->pos] <= '9')) {
            pano_throw("json_parse() failed: invalid number");
        }
        if (r->src[r->pos] == '0') {
            r->pos++;
        } else {
            while (r->pos < r->len && r->src[r->pos] >= '0' && r->src[r->pos] <= '9') {
                r->pos++;
            }
        }
        int is_float = 0;
        if (r->pos < r->len && r->src[r->pos] == '.') {
            is_float = 1;
            r->pos++;
            if (r->pos >= r->len || !(r->src[r->pos] >= '0' && r->src[r->pos] <= '9')) {
                pano_throw("json_parse() failed: invalid fraction");
            }
            while (r->pos < r->len && r->src[r->pos] >= '0' && r->src[r->pos] <= '9') {
                r->pos++;
            }
        }
        if (r->pos < r->len && (r->src[r->pos] == 'e' || r->src[r->pos] == 'E')) {
            is_float = 1;
            r->pos++;
            if (r->pos < r->len && (r->src[r->pos] == '+' || r->src[r->pos] == '-')) {
                r->pos++;
            }
            if (r->pos >= r->len || !(r->src[r->pos] >= '0' && r->src[r->pos] <= '9')) {
                pano_throw("json_parse() failed: invalid exponent");
            }
            while (r->pos < r->len && r->src[r->pos] >= '0' && r->src[r->pos] <= '9') {
                r->pos++;
            }
        }
        size_t nlen = r->pos - start;
        char *tmp = (char *)pano_alloc(nlen + 1);
        memcpy(tmp, r->src + start, nlen);
        tmp[nlen] = '\0';
        if (is_float) {
            return pano_float_value(strtod(tmp, NULL));
        }
        errno = 0;
        char *end = NULL;
        long long parsed = strtoll(tmp, &end, 10);
        if (errno == ERANGE) {
            return pano_float_value(strtod(tmp, NULL));
        }
        return pano_int_value((int64_t)parsed);
    }
    pano_throw("json_parse() failed: unexpected token");
    return pano_null_value();
}

static PanoValue pano_builtin_json_parse(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("json_parse() expects 1 argument, got %d", count);
    }
    if (args[0].tag != PANO_STR) {
        pano_throw("json_parse() expects a string");
    }
    PanoJsonReader r = {args[0].as.obj->data, args[0].as.obj->len, 0};
    PanoValue value = pano_json_read_value(&r, 0);
    pano_json_ws(&r);
    if (r.pos != r.len) {
        pano_throw("json_parse() failed: extra data after JSON value");
    }
    return value;
}

static void pano_json_write_str(PanoJsonBuf *buf, const char *data, size_t len) {
    static const char HEX[] = "0123456789abcdef";
    pano_jbuf_write(buf, "\"", 1);
    for (size_t i = 0; i < len; i++) {
        unsigned char ch = (unsigned char)data[i];
        switch (ch) {
        case '"':  pano_jbuf_write(buf, "\\\"", 2); break;
        case '\\': pano_jbuf_write(buf, "\\\\", 2); break;
        case '\b': pano_jbuf_write(buf, "\\b", 2); break;
        case '\f': pano_jbuf_write(buf, "\\f", 2); break;
        case '\n': pano_jbuf_write(buf, "\\n", 2); break;
        case '\r': pano_jbuf_write(buf, "\\r", 2); break;
        case '\t': pano_jbuf_write(buf, "\\t", 2); break;
        default:
            if (ch < 0x20) {
                char esc[6] = {'\\', 'u', '0', '0', HEX[(ch >> 4) & 15], HEX[ch & 15]};
                pano_jbuf_write(buf, esc, 6);
            } else {
                pano_jbuf_write(buf, (const char *)&ch, 1);
            }
        }
    }
    pano_jbuf_write(buf, "\"", 1);
}

static void pano_json_write_value(PanoJsonBuf *buf, PanoValue value) {
    switch (value.tag) {
    case PANO_NULL:
        pano_jbuf_write(buf, "null", 4);
        return;
    case PANO_BOOL:
        if (value.as.b) pano_jbuf_write(buf, "true", 4);
        else pano_jbuf_write(buf, "false", 5);
        return;
    case PANO_INT: {
        char tmp[32];
        int n = snprintf(tmp, sizeof(tmp), "%lld", (long long)value.as.i);
        pano_jbuf_write(buf, tmp, (size_t)n);
        return;
    }
    case PANO_FLOAT: {
        char tmp[64];
        pano_format_float(tmp, sizeof(tmp), value.as.f);
        pano_jbuf_write(buf, tmp, strlen(tmp));
        return;
    }
    case PANO_STR:
        pano_json_write_str(buf, value.as.obj->data, value.as.obj->len);
        return;
    case PANO_LIST: {
        PanoObj *list = value.as.obj;
        pano_jbuf_write(buf, "[", 1);
        for (size_t i = 0; i < list->count; i++) {
            if (i > 0) pano_jbuf_write(buf, ", ", 2);
            pano_json_write_value(buf, list->items[i]);
        }
        pano_jbuf_write(buf, "]", 1);
        return;
    }
    case PANO_DICT: {
        PanoObj *dict = value.as.obj;
        pano_jbuf_write(buf, "{", 1);
        for (size_t i = 0; i < dict->count; i++) {
            if (i > 0) pano_jbuf_write(buf, ", ", 2);
            const char *k = pano_stringify(dict->keys[i]);
            pano_json_write_str(buf, k, strlen(k));
            pano_jbuf_write(buf, ": ", 2);
            pano_json_write_value(buf, dict->values[i]);
        }
        pano_jbuf_write(buf, "}", 1);
        return;
    }
    default:
        pano_throw("json_stringify() failed: value of type '%s' is not JSON serializable",
                  pano_type_name(value));
    }
}

static PanoValue pano_builtin_json_stringify(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("json_stringify() expects 1 argument, got %d", count);
    }
    PanoJsonBuf buf = {NULL, 0, 0};
    pano_json_write_value(&buf, args[0]);
    return pano_str_new(buf.data ? buf.data : "", buf.len);
}

/* ---- sha256 / hmac_sha256_hex / read_bytes / write_bytes / has_builtin ---- */

typedef struct PanoSha256Ctx {
    uint32_t state[8];
    uint64_t bitlen;
    unsigned char data[64];
    size_t datalen;
} PanoSha256Ctx;

static const uint32_t PANO_SHA256_K[64] = {
    0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u,
    0x3956c25bu, 0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u,
    0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u,
    0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u, 0xc19bf174u,
    0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu,
    0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau,
    0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u,
    0xc6e00bf3u, 0xd5a79147u, 0x06ca6351u, 0x14292967u,
    0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu, 0x53380d13u,
    0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
    0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u,
    0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u,
    0x19a4c116u, 0x1e376c08u, 0x2748774cu, 0x34b0bcb5u,
    0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu, 0x682e6ff3u,
    0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u,
    0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u
};

static uint32_t pano_sha256_rotr(uint32_t x, unsigned int n) {
    return (x >> n) | (x << (32u - n));
}

static void pano_sha256_transform(PanoSha256Ctx *ctx, const unsigned char block[64]) {
    uint32_t m[64];
    for (int i = 0; i < 16; i++) {
        m[i] = ((uint32_t)block[i * 4] << 24)
             | ((uint32_t)block[i * 4 + 1] << 16)
             | ((uint32_t)block[i * 4 + 2] << 8)
             | ((uint32_t)block[i * 4 + 3]);
    }
    for (int i = 16; i < 64; i++) {
        uint32_t s0 = pano_sha256_rotr(m[i - 15], 7)
                    ^ pano_sha256_rotr(m[i - 15], 18)
                    ^ (m[i - 15] >> 3);
        uint32_t s1 = pano_sha256_rotr(m[i - 2], 17)
                    ^ pano_sha256_rotr(m[i - 2], 19)
                    ^ (m[i - 2] >> 10);
        m[i] = m[i - 16] + s0 + m[i - 7] + s1;
    }
    uint32_t a = ctx->state[0], b = ctx->state[1], c = ctx->state[2], d = ctx->state[3];
    uint32_t e = ctx->state[4], f = ctx->state[5], g = ctx->state[6], h = ctx->state[7];
    for (int i = 0; i < 64; i++) {
        uint32_t S1 = pano_sha256_rotr(e, 6) ^ pano_sha256_rotr(e, 11) ^ pano_sha256_rotr(e, 25);
        uint32_t ch = (e & f) ^ ((~e) & g);
        uint32_t temp1 = h + S1 + ch + PANO_SHA256_K[i] + m[i];
        uint32_t S0 = pano_sha256_rotr(a, 2) ^ pano_sha256_rotr(a, 13) ^ pano_sha256_rotr(a, 22);
        uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
        uint32_t temp2 = S0 + maj;
        h = g; g = f; f = e; e = d + temp1;
        d = c; c = b; b = a; a = temp1 + temp2;
    }
    ctx->state[0] += a; ctx->state[1] += b; ctx->state[2] += c; ctx->state[3] += d;
    ctx->state[4] += e; ctx->state[5] += f; ctx->state[6] += g; ctx->state[7] += h;
}

static void pano_sha256_init(PanoSha256Ctx *ctx) {
    ctx->datalen = 0;
    ctx->bitlen = 0;
    ctx->state[0] = 0x6a09e667u;
    ctx->state[1] = 0xbb67ae85u;
    ctx->state[2] = 0x3c6ef372u;
    ctx->state[3] = 0xa54ff53au;
    ctx->state[4] = 0x510e527fu;
    ctx->state[5] = 0x9b05688cu;
    ctx->state[6] = 0x1f83d9abu;
    ctx->state[7] = 0x5be0cd19u;
}

static void pano_sha256_update(PanoSha256Ctx *ctx, const unsigned char *data, size_t len) {
    for (size_t i = 0; i < len; i++) {
        ctx->data[ctx->datalen++] = data[i];
        if (ctx->datalen == 64) {
            pano_sha256_transform(ctx, ctx->data);
            ctx->bitlen += 512;
            ctx->datalen = 0;
        }
    }
}

static void pano_sha256_final(PanoSha256Ctx *ctx, unsigned char out[32]) {
    size_t i = ctx->datalen;
    ctx->bitlen += (uint64_t)ctx->datalen * 8u;
    if (ctx->datalen < 56) {
        ctx->data[i++] = 0x80;
        while (i < 56) ctx->data[i++] = 0;
    } else {
        ctx->data[i++] = 0x80;
        while (i < 64) ctx->data[i++] = 0;
        pano_sha256_transform(ctx, ctx->data);
        memset(ctx->data, 0, 56);
    }
    for (int j = 0; j < 8; j++) {
        ctx->data[63 - j] = (unsigned char)((ctx->bitlen >> (j * 8)) & 0xffu);
    }
    pano_sha256_transform(ctx, ctx->data);
    for (int j = 0; j < 8; j++) {
        out[j * 4]     = (unsigned char)((ctx->state[j] >> 24) & 0xffu);
        out[j * 4 + 1] = (unsigned char)((ctx->state[j] >> 16) & 0xffu);
        out[j * 4 + 2] = (unsigned char)((ctx->state[j] >> 8) & 0xffu);
        out[j * 4 + 3] = (unsigned char)(ctx->state[j] & 0xffu);
    }
}

static void pano_sha256_raw(const unsigned char *data, size_t len, unsigned char out[32]) {
    PanoSha256Ctx ctx;
    pano_sha256_init(&ctx);
    pano_sha256_update(&ctx, data, len);
    pano_sha256_final(&ctx, out);
}

static PanoValue pano_builtin_sha256(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("sha256() expects 1 argument, got %d", count);
    }
    size_t len = 0;
    unsigned char *raw = pano_extract_raw_bytes(args[0], "sha256()", &len);
    unsigned char digest[32];
    pano_sha256_raw(raw, len, digest);
    PanoValue list = pano_list_new();
    for (int i = 0; i < 32; i++) {
        pano_list_push(list.as.obj, pano_int_value((int64_t)digest[i]));
    }
    return list;
}

static PanoValue pano_builtin_hmac_sha256_hex(PanoValue *args, int count) {
    static const char HEX[] = "0123456789abcdef";
    if (count != 2) {
        pano_throw("hmac_sha256_hex() expects 2 arguments, got %d", count);
    }
    size_t key_len = 0, msg_len = 0;
    unsigned char *key = pano_extract_raw_bytes(args[0], "hmac_sha256_hex", &key_len);
    unsigned char *msg = pano_extract_raw_bytes(args[1], "hmac_sha256_hex", &msg_len);
    unsigned char k_pad[64];
    memset(k_pad, 0, sizeof(k_pad));
    if (key_len > 64) {
        pano_sha256_raw(key, key_len, k_pad);
    } else if (key_len > 0) {
        memcpy(k_pad, key, key_len);
    }
    unsigned char ipad[64], opad[64];
    for (int i = 0; i < 64; i++) {
        ipad[i] = k_pad[i] ^ 0x36u;
        opad[i] = k_pad[i] ^ 0x5cu;
    }
    unsigned char inner[32], outer[32];
    PanoSha256Ctx ctx;
    pano_sha256_init(&ctx);
    pano_sha256_update(&ctx, ipad, 64);
    if (msg_len > 0) pano_sha256_update(&ctx, msg, msg_len);
    pano_sha256_final(&ctx, inner);

    pano_sha256_init(&ctx);
    pano_sha256_update(&ctx, opad, 64);
    pano_sha256_update(&ctx, inner, 32);
    pano_sha256_final(&ctx, outer);

    char out[65];
    for (int i = 0; i < 32; i++) {
        out[i * 2] = HEX[(outer[i] >> 4) & 0x0fu];
        out[i * 2 + 1] = HEX[outer[i] & 0x0fu];
    }
    out[64] = '\0';
    return pano_str_new(out, 64);
}

static PanoValue pano_builtin_write_bytes(PanoValue *args, int count) {
    if (count != 2) {
        pano_throw("write_bytes() expects 2 arguments, got %d", count);
    }
    const char *path = pano_file_path("write_bytes", args[0]);
    if (args[1].tag != PANO_LIST) {
        pano_throw("write_bytes() expects a list of bytes");
    }
    PanoObj *list = args[1].as.obj;
    unsigned char *payload = (unsigned char *)pano_alloc(list->count ? list->count : 1);
    for (size_t i = 0; i < list->count; i++) {
        PanoValue v = list->items[i];
        if (v.tag != PANO_INT) {
            pano_throw("write_bytes() expects a list of bytes");
        }
        if (v.as.i < 0 || v.as.i > 255) {
            pano_throw("write_bytes() expects bytes between 0 and 255");
        }
        payload[i] = (unsigned char)v.as.i;
    }
    FILE *handle = fopen(path, "wb");
    if (handle == NULL) {
        pano_throw("cannot write '%s': %s", path, strerror(errno));
    }
    if (list->count > 0) {
        fwrite(payload, 1, list->count, handle);
    }
    fclose(handle);
    return pano_int_value((int64_t)list->count);
}

static PanoValue pano_builtin_read_bytes(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("read_bytes() expects 1 argument, got %d", count);
    }
    const char *path = pano_file_path("read_bytes", args[0]);
    FILE *handle = fopen(path, "rb");
    if (handle == NULL) {
        pano_throw("cannot read '%s': %s", path, strerror(errno));
    }
    PanoValue list = pano_list_new();
    unsigned char buf[4096];
    for (;;) {
        size_t got = fread(buf, 1, sizeof(buf), handle);
        for (size_t i = 0; i < got; i++) {
            pano_list_push(list.as.obj, pano_int_value((int64_t)buf[i]));
        }
        if (got == 0) {
            break;
        }
    }
    fclose(handle);
    return list;
}

static PanoValue pano_builtin_has_builtin(PanoValue *args, int count) {
    if (count != 1) {
        pano_throw("has_builtin() expects one name");
    }
    if (args[0].tag != PANO_STR) {
        pano_throw("has_builtin() expects a string");
    }
    const char *name = args[0].as.obj->data;
    size_t len = args[0].as.obj->len;
    if (pano_globals_env == NULL || strlen(name) != len) {
        return pano_bool_value(0);
    }
    int pos = pano_env_find(pano_globals_env, name);
    return pano_bool_value(pos >= 0 && pano_globals_env->entries[pos].value.tag == PANO_BUILTIN);
}

int main(int argc, char **argv) {
    pano_program_argc = argc;
    pano_program_argv = argv;
    PanoEnv *globals = pano_env_new(NULL);
    pano_globals_env = globals;
    pano_define_builtin(globals, "print", pano_builtin_print);
    pano_define_builtin(globals, "len", pano_builtin_len);
    pano_define_builtin(globals, "str", pano_builtin_str);
    pano_define_builtin(globals, "int", pano_builtin_int);
    pano_define_builtin(globals, "float", pano_builtin_float);
    pano_define_builtin(globals, "bool", pano_builtin_bool);
    pano_define_builtin(globals, "type_of", pano_builtin_type_of);
    pano_define_builtin(globals, "abs", pano_builtin_abs);
    pano_define_builtin(globals, "min", pano_builtin_min);
    pano_define_builtin(globals, "max", pano_builtin_max);
    pano_define_builtin(globals, "sum", pano_builtin_sum);
    pano_define_builtin(globals, "any", pano_builtin_any);
    pano_define_builtin(globals, "all", pano_builtin_all);
    pano_define_builtin(globals, "zip", pano_builtin_zip);
    pano_define_builtin(globals, "enumerate", pano_builtin_enumerate);
    pano_define_builtin(globals, "sorted", pano_builtin_sorted);
    pano_define_builtin(globals, "reversed", pano_builtin_reversed);
    pano_define_builtin(globals, "range", pano_builtin_range);
    pano_define_builtin(globals, "chr", pano_builtin_chr);
    pano_define_builtin(globals, "ord", pano_builtin_ord);
    pano_define_builtin(globals, "read_file", pano_builtin_read_file);
    pano_define_builtin(globals, "write_file", pano_builtin_write_file);
    pano_define_builtin(globals, "append_file", pano_builtin_append_file);
    pano_define_builtin(globals, "file_exists", pano_builtin_file_exists);
    pano_define_builtin(globals, "getenv", pano_builtin_getenv);
    pano_define_builtin(globals, "getenv_or", pano_builtin_getenv_or);
    pano_define_builtin(globals, "now", pano_builtin_now);
    pano_define_builtin(globals, "list_dir", pano_builtin_list_dir);
    pano_define_builtin(globals, "make_dir", pano_builtin_make_dir);
    pano_define_builtin(globals, "mutex", pano_builtin_mutex);
    pano_define_builtin(globals, "lock", pano_builtin_lock);
    pano_define_builtin(globals, "unlock", pano_builtin_unlock);
    pano_define_builtin(globals, "set", pano_builtin_set);
    pano_define_builtin(globals, "secret", pano_builtin_secret);
    pano_define_builtin(globals, "dump", pano_builtin_dump);
    pano_define_builtin(globals, "Ok", pano_builtin_Ok);
    pano_define_builtin(globals, "Err", pano_builtin_Err);
    pano_define_builtin(globals, "is_ok", pano_builtin_is_ok);
    pano_define_builtin(globals, "is_err", pano_builtin_is_err);
    pano_define_builtin(globals, "some", pano_builtin_some);
    pano_define_builtin(globals, "none", pano_builtin_none);
    pano_define_builtin(globals, "is_some", pano_builtin_is_some);
    pano_define_builtin(globals, "is_none", pano_builtin_is_none);
    pano_define_builtin(globals, "spawn", pano_builtin_spawn);
    pano_define_builtin(globals, "task_join", pano_builtin_task_join);
    pano_define_builtin(globals, "task_done", pano_builtin_task_done);
    pano_define_builtin(globals, "cancel", pano_builtin_cancel);
    pano_define_builtin(globals, "task_cancelled", pano_builtin_task_cancelled);
    pano_define_builtin(globals, "sleep", pano_builtin_sleep);
    pano_define_builtin(globals, "exit", pano_builtin_exit);
    pano_define_builtin(globals, "input", pano_builtin_input);
    pano_define_builtin(globals, "args", pano_builtin_args);
    pano_define_builtin(globals, "index_of", pano_builtin_index_of);
    pano_define_builtin(globals, "starts_with", pano_builtin_starts_with);
    pano_define_builtin(globals, "ends_with", pano_builtin_ends_with);
    pano_define_builtin(globals, "trim", pano_builtin_trim);
    pano_define_builtin(globals, "lower", pano_builtin_lower);
    pano_define_builtin(globals, "upper", pano_builtin_upper);
    pano_define_builtin(globals, "replace", pano_builtin_replace);
    pano_define_builtin(globals, "split", pano_builtin_split);
    pano_define_builtin(globals, "__method", pano_builtin___method);
    pano_define_builtin(globals, "substring", pano_builtin_substring);
    pano_define_builtin(globals, "join", pano_builtin_join);
    pano_define_builtin(globals, "utf8_bytes", pano_builtin_utf8_bytes);
    pano_define_builtin(globals, "utf8_string", pano_builtin_utf8_string);
    pano_define_builtin(globals, "bytes_from_list", pano_builtin_bytes_from_list);
    pano_define_builtin(globals, "bytes_to_list", pano_builtin_bytes_to_list);
    pano_define_builtin(globals, "bytes_len", pano_builtin_bytes_len);
    pano_define_builtin(globals, "bytes_concat", pano_builtin_bytes_concat);
    pano_define_builtin(globals, "bytes_slice", pano_builtin_bytes_slice);
    pano_define_builtin(globals, "bytes_append", pano_builtin_bytes_append);
    pano_define_builtin(globals, "fail_with", pano_builtin_fail_with);
    pano_define_builtin(globals, "fail_with_message", pano_builtin_fail_with_message);
    pano_define_builtin(globals, "error_code", pano_builtin_error_code);
    pano_define_builtin(globals, "error_message", pano_builtin_error_message);
    pano_define_builtin(globals, "is_error", pano_builtin_is_error);
    pano_define_builtin(globals, "json_parse", pano_builtin_json_parse);
    pano_define_builtin(globals, "json_stringify", pano_builtin_json_stringify);
    pano_define_builtin(globals, "hex_encode", pano_builtin_hex_encode);
    pano_define_builtin(globals, "hex_decode", pano_builtin_hex_decode);
    pano_define_builtin(globals, "base64_encode", pano_builtin_base64_encode);
    pano_define_builtin(globals, "base64_decode", pano_builtin_base64_decode);
    pano_define_builtin(globals, "base64url_encode", pano_builtin_base64url_encode);
    pano_define_builtin(globals, "base64url_decode", pano_builtin_base64url_decode);
    pano_define_builtin(globals, "timing_safe_equal", pano_builtin_timing_safe_equal);
    pano_define_builtin(globals, "url_encode", pano_builtin_url_encode);
    pano_define_builtin(globals, "url_decode", pano_builtin_url_decode);
    pano_define_builtin(globals, "sha256", pano_builtin_sha256);
    pano_define_builtin(globals, "hmac_sha256_hex", pano_builtin_hmac_sha256_hex);
    pano_define_builtin(globals, "read_bytes", pano_builtin_read_bytes);
    pano_define_builtin(globals, "write_bytes", pano_builtin_write_bytes);
    pano_define_builtin(globals, "has_builtin", pano_builtin_has_builtin);
    pano_arena_init_thread();
    PanoValue result = pano_module_code(globals);
    (void)result;
    if (!pano_task_running()) {
        pano_arena_release();
    }
    return 0;
}

#endif /* PANO_C_RUNTIME_H */
