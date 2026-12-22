/*
 * ============================================================================
 *  SIMULATOR  -  runs of the year-plan net
 * ============================================================================
 *
 *  THE QUESTION THIS PROGRAM ANSWERS
 *      "If the year starts with this opening stock, and the batches fire in
 *       this way, how many runs complete the year and how many stop early?"
 *
 *  A SMALL PICTURE OF ONE RUN
 *      stock of products  -->  an industry can fire one batch if every input
 *                              of that batch is in stock ("it is enabled")
 *      firing a batch     -->  takes its inputs out of the stock,
 *                              puts its outputs into the stock
 *      the run goes on    -->  until every industry has fired 52 batches
 *                              (the year is completed), or until nothing
 *                              can fire (a deadlock)
 *
 *  HOW STEP 4 CALLS IT (you can also call it by hand)
 *      ./simulator plan=FILE weeks=9 runs=10000 seed=12345 rule=random
 *
 *      plan=FILE         the plan of the year, written by step 2
 *      weeks=9           opening stock: 9 weeks of use of every product (a decimal
 *                        number such as 51.85 is read exactly, digit by digit)
 *      runs=10000        how many runs to make
 *      seed=12345        starting point of the random numbers (same seed, same runs)
 *      rule=random       at each step one enabled transition is chosen with equal chances
 *      rule=rounds       no chance: every import delivery once, then every industry once,
 *                        and again, 52 times (paper, Proposition 2)
 *
 *      Optional, only with rule=random:
 *      last=50           industry number 50 fires only when no other transition can fire
 *      first=48          industry number 48 fires whenever it is enabled
 *
 *      Optional:
 *      week_of_use=FILE  measure a "week of use" with the numbers in FILE (one per
 *                        product) in place of the plan's own use
 *      save_stops=FILE   for every run that stops early: save the batches left and the
 *                        final stock (step 6 reads this file)
 *      save_order=FILE   save the order of the firings of the first run that stops
 *                        early (step 5 replays it)
 *      save_opening_stock=FILE   save the opening stock, one number per product
 *                        (step 4 compares it with the opening stock that Python computes)
 *
 *      An argument with another name, or a number that is not a whole number
 *      in its allowed range, stops the program with a message.
 *
 *  WHAT IT PRINTS
 *      One line, for example:
 *      rule=random weeks=9 runs=10000 completed=9284 stopped=716 ...
 *
 *  NUMBERING
 *      Products and industries are numbered from 0, in the order of the tables.
 *      A transition is a number: 0, 1, 2, ... are the industries; after them come
 *      the import deliveries, one for each imported product.
 *
 *  MAP OF THIS FILE
 *      Part 1  the plan (what one batch takes and adds)
 *      Part 2  lists that make the program fast
 *      Part 3  random numbers                         (you can skip it)
 *      Part 4  the state of one run
 *      Part 5  firing a transition
 *      Part 6  choosing the next transition  <-- the rules of the paper are here
 *      Part 7  reading the command line and the plan  (you can skip it)
 *      Part 8  main: make the runs and count
 *
 *  Paper: Sections 5, 6.4 and 7.
 */

#include <errno.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_SECTORS 256              /* the tables have 80 or 240 products and industries */
#define BATCHES_PER_YEAR 52          /* N in the paper: every industry fires 52 batches */
#define MAX_FIRINGS (BATCHES_PER_YEAR * 2 * MAX_SECTORS)
#define NOTHING_CAN_FIRE (-1)
#define NO_INDUSTRY (-1)


/* ============================================================================
 *  PART 1  -  THE PLAN
 *  What one batch of each industry takes and adds. These numbers never change
 *  during the runs. Step 2 computes them from the supply and use tables.
 * ========================================================================== */

static int number_of_products;       /* places for products */
static int number_of_industries;     /* industry transitions */

/* takes[i][j]  tokens that one batch of industry j takes from product i   (paper: a~ij) */
/* adds[i][j]   tokens that one batch of industry j adds to product i      (paper: b~ij) */
static long long takes[MAX_SECTORS][MAX_SECTORS];
static long long adds[MAX_SECTORS][MAX_SECTORS];

/* import_delivery[i]  tokens of product i in one import delivery          (paper: m~i)  */
static long long import_delivery[MAX_SECTORS];

/* The imported products, in the order of the tables. Import delivery number k
 * (k = 0, 1, 2, ...) brings product imported_product[k]. */
static int number_of_imported_products;
static int imported_product[MAX_SECTORS];

/* week_of_use[i]    what all industries take from product i in one batch each (paper: u_i)   */
/* final_demand[i]   what is left for final users per batch                    (paper: f~i)   */
/* opening_stock[i]  tokens of product i at the start of every run             (paper: z0i)   */
static long long week_of_use[MAX_SECTORS];
static long long final_demand[MAX_SECTORS];
static long long opening_stock[MAX_SECTORS];

static long firings_of_a_completed_run;   /* 52 x (industries + imported products) */


/* The opening stock in weeks, as it is written on the command line.
 * It is kept as whole numbers and never becomes a floating-point number:
 *
 *      "51.85"   ->   whole_weeks = 51,   parts = 85,   parts_per_week = 100
 *      "9"       ->   whole_weeks = 9,    parts = 0,    parts_per_week = 1
 *
 * Reason: a computer cannot hold 51.85 exactly as a floating-point number. It
 * holds 51.85000000000000142, and "rounded up to a whole token" would then give
 * one token too many for some products. */
static long long whole_weeks;
static long long parts;
static long long parts_per_week;

static void stop_with_message(const char *message);      /* written in Part 7 */

static void read_the_weeks(const char *text)
{
    const char *c = text;
    int digits = 0;
    int digits_after_the_point = 0;

    whole_weeks = 0;
    parts = 0;
    parts_per_week = 1;
    for (; *c >= '0' && *c <= '9' && digits < 6; c++, digits++)
        whole_weeks = whole_weeks * 10 + (*c - '0');
    if (*c == '.') {
        for (c++; *c >= '0' && *c <= '9' && digits_after_the_point < 9; c++, digits++, digits_after_the_point++) {
            parts = parts * 10 + (*c - '0');
            parts_per_week *= 10;
        }
    }
    if (digits == 0 || *c != '\0')
        stop_with_message("weeks must be written with digits and at most one point, like 9 or 51.85 "
                          "(at most 6 digits before the point and 9 after it)");
}


/* Equation 6 of the paper: every product starts with `weeks` weeks of its use,
 * rounded up to a whole token:
 *
 *      opening stock  =  whole_weeks x use  +  ( parts x use / parts_per_week, rounded up )
 *
 * Example, steam with 13 weeks:     13 x 306,853 = 3,989,089 tokens.
 * Example, water with 51.85 weeks:  51 x 14,040,159 + (85 x 14,040,159 / 100, rounded up).
 * shared.py computes the same number with exact fractions. */
static void set_the_opening_stock(void)
{
    /* The largest week of use for which the numbers below fit into a 64-bit
     * whole number. The plans of the study are more than a million times smaller. */
    long long largest_use = 4000000000000000000LL / (whole_weeks + parts_per_week);

    for (int product = 0; product < number_of_products; product++) {
        long long use = week_of_use[product];
        if (use < 0 || use > largest_use)
            stop_with_message("a week of use is negative or too large for this number of weeks");
        long long rounded_up = (parts * use + parts_per_week - 1) / parts_per_week;
        opening_stock[product] = whole_weeks * use + rounded_up;
    }
}


/* ============================================================================
 *  PART 2  -  LISTS THAT MAKE THE PROGRAM FAST
 *
 *  A run has thousands of firings. After each firing the program must know
 *  which industries are enabled. Checking every input of every industry each
 *  time is slow, so the program keeps the lists A and B.
 *
 *  LIST A, for each industry: the products whose stock changes when it fires,
 *  and by how much (adds - takes).
 *
 *  LIST B, for each product: the industries that use it, sorted from the one
 *  that needs the least to the one that needs the most. Example for one product:
 *
 *        users, sorted:     industry 7   industry 2   industry 9   industry 4
 *        each one needs:        120          300          950         4000
 *
 *        stock = 500  -->  the first 2 users have enough, the last 2 do not.
 *
 *  The program remembers "the first 2 have enough" (Part 4). When the stock
 *  changes, it only has to move that mark to the right or to the left.
 * ========================================================================== */

/* LIST A */
static int       number_of_changes[MAX_SECTORS];              /* per industry */
static int       changed_product[MAX_SECTORS][MAX_SECTORS];   /* [industry][position] */
static long long change[MAX_SECTORS][MAX_SECTORS];            /* adds - takes, never 0 */

/* LIST B */
static int       number_of_users[MAX_SECTORS];                /* per product */
static int       user[MAX_SECTORS][MAX_SECTORS];              /* [product][position], sorted by need */
static long long need[MAX_SECTORS][MAX_SECTORS];              /* what that user takes in one batch */


static void make_the_lists(void)
{
    /* LIST A: what each industry changes. */
    for (int industry = 0; industry < number_of_industries; industry++) {
        int count = 0;
        for (int product = 0; product < number_of_products; product++) {
            long long net = adds[product][industry] - takes[product][industry];
            if (net != 0) {
                changed_product[industry][count] = product;
                change[industry][count] = net;
                count += 1;
            }
        }
        number_of_changes[industry] = count;
    }

    /* LIST B: the users of each product, sorted by need (smallest first).
     * Each user is put into its place among the users already in the list. */
    for (int product = 0; product < number_of_products; product++) {
        int count = 0;
        for (int industry = 0; industry < number_of_industries; industry++) {
            long long its_need = takes[product][industry];
            if (its_need == 0)
                continue;                                  /* not a user of this product */
            int place = count;
            while (place > 0 && need[product][place - 1] > its_need) {
                user[product][place] = user[product][place - 1];     /* move one to the right */
                need[product][place] = need[product][place - 1];
                place -= 1;
            }
            user[product][place] = industry;
            need[product][place] = its_need;
            count += 1;
        }
        number_of_users[product] = count;
    }
}


/* ============================================================================
 *  PART 3  -  RANDOM NUMBERS                      (you can skip this part)
 *
 *  A standard generator (xoshiro256**, started with splitmix64). The only
 *  thing to know: random_number_below(n) returns 0, 1, ..., n-1 with equal
 *  chances, and the same seed always gives the same sequence.
 * ========================================================================== */

static uint64_t generator[4];

static uint64_t rotate_left(uint64_t x, int k)
{
    return (x << k) | (x >> (64 - k));
}

static uint64_t next_random_bits(void)
{
    uint64_t result = rotate_left(generator[1] * 5, 7) * 9;
    uint64_t t = generator[1] << 17;
    generator[2] ^= generator[0];
    generator[3] ^= generator[1];
    generator[1] ^= generator[2];
    generator[0] ^= generator[3];
    generator[2] ^= t;
    generator[3] = rotate_left(generator[3], 45);
    return result;
}

static void start_the_random_numbers(uint64_t seed)
{
    uint64_t s = seed;
    for (int k = 0; k < 4; k++) {
        s += 0x9e3779b97f4a7c15ULL;
        uint64_t z = s;
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
        generator[k] = z ^ (z >> 31);
    }
}

/* A whole number from 0 to n-1, each with exactly the same chance. */
static uint32_t random_number_below(uint32_t n)
{
    uint64_t bits = next_random_bits() >> 32;
    uint64_t product = bits * (uint64_t)n;
    uint32_t low_part = (uint32_t)product;
    if (low_part < n) {
        uint32_t limit = (uint32_t)(-n) % n;
        while (low_part < limit) {                    /* rare: draw again to keep the chances equal */
            bits = next_random_bits() >> 32;
            product = bits * (uint64_t)n;
            low_part = (uint32_t)product;
        }
    }
    return (uint32_t)(product >> 32);
}


/* ============================================================================
 *  PART 4  -  THE STATE OF ONE RUN
 *  Everything that changes while a run goes on.
 * ========================================================================== */

static long long stock[MAX_SECTORS];             /* tokens of each product now (the marking) */
static int batches_left[MAX_SECTORS];            /* per industry: batches it still has to fire */
static int deliveries_left[MAX_SECTORS];         /* per imported product: deliveries still to come */

/* The mark of LIST B. For product i, the first users_with_enough[i] users in
 * the sorted list have enough of it; the others do not. */
static int users_with_enough[MAX_SECTORS];

/* For industry j: how many of its inputs are short. The industry is enabled
 * when this number is 0 (and it has batches left). */
static int inputs_short[MAX_SECTORS];

static int order_of_firings[MAX_FIRINGS];        /* the transitions of this run, in order */


/* The stock of `product` has just changed. Move the mark of LIST B, and tell
 * every user that the mark passes whether it gained or lost this input. */
static void the_stock_changed(int product)
{
    /* The stock went up: more users may have enough now. Move the mark to the right. */
    while (users_with_enough[product] < number_of_users[product]
           && need[product][users_with_enough[product]] <= stock[product]) {
        inputs_short[user[product][users_with_enough[product]]] -= 1;
        users_with_enough[product] += 1;
    }
    /* The stock went down: some users may lack it now. Move the mark to the left. */
    while (users_with_enough[product] > 0
           && need[product][users_with_enough[product] - 1] > stock[product]) {
        users_with_enough[product] -= 1;
        inputs_short[user[product][users_with_enough[product]]] += 1;
    }
}


static void start_a_run(void)
{
    for (int industry = 0; industry < number_of_industries; industry++) {
        batches_left[industry] = BATCHES_PER_YEAR;
        inputs_short[industry] = 0;
    }
    for (int k = 0; k < number_of_imported_products; k++)
        deliveries_left[k] = BATCHES_PER_YEAR;

    for (int product = 0; product < number_of_products; product++) {
        stock[product] = opening_stock[product];
        /* Put the mark of LIST B where it belongs for the opening stock:
         * at first every user counts as short, then the mark moves right. */
        users_with_enough[product] = 0;
        for (int position = 0; position < number_of_users[product]; position++)
            inputs_short[user[product][position]] += 1;
        the_stock_changed(product);
    }
}


static int industry_is_enabled(int industry)
{
    return batches_left[industry] > 0 && inputs_short[industry] == 0;
}


/* ============================================================================
 *  PART 5  -  FIRING A TRANSITION
 * ========================================================================== */

static void fire_a_batch(int industry)
{
    batches_left[industry] -= 1;
    for (int position = 0; position < number_of_changes[industry]; position++) {
        int product = changed_product[industry][position];
        stock[product] += change[industry][position];        /* adds - takes */
        the_stock_changed(product);
    }
}

static void fire_an_import_delivery(int k)
{
    int product = imported_product[k];
    deliveries_left[k] -= 1;
    stock[product] += import_delivery[product];
    the_stock_changed(product);
}

/* A transition number below number_of_industries is an industry;
 * the numbers after that are the import deliveries. */
static void fire(int transition)
{
    if (transition < number_of_industries)
        fire_a_batch(transition);
    else
        fire_an_import_delivery(transition - number_of_industries);
}


/* ============================================================================
 *  PART 6  -  CHOOSING THE NEXT TRANSITION
 *  The rules of the paper. Each function returns the number of the transition
 *  to fire, or NOTHING_CAN_FIRE.
 * ========================================================================== */

static int industry_that_fires_last = NO_INDUSTRY;    /* set by last=  on the command line */
static int industry_that_fires_first = NO_INDUSTRY;   /* set by first= on the command line */


/* RULE "random" (paper, Section 7).
 * Make the list of everything that can fire now, then pick one with equal chances.
 *
 * An industry can be treated in a special way (paper, Table 4):
 *   - the industry that fires last is left out of the list;
 *     it fires only when the list is empty;
 *   - the industry that fires first fires at once whenever it is enabled.
 * In a plain random run there are no such industries. */
static int choose_at_random(void)
{
    static int can_fire[2 * MAX_SECTORS];
    int count = 0;
    int the_last_one_is_enabled = 0;
    int the_first_one_is_enabled = 0;

    for (int industry = 0; industry < number_of_industries; industry++) {
        if (!industry_is_enabled(industry))
            continue;
        if (industry == industry_that_fires_last) {
            the_last_one_is_enabled = 1;               /* remembered, but kept out of the list */
            continue;
        }
        if (industry == industry_that_fires_first)
            the_first_one_is_enabled = 1;
        can_fire[count] = industry;
        count += 1;
    }
    for (int k = 0; k < number_of_imported_products; k++) {
        if (deliveries_left[k] > 0) {                  /* an import delivery needs no input */
            can_fire[count] = number_of_industries + k;
            count += 1;
        }
    }

    if (the_first_one_is_enabled)
        return industry_that_fires_first;
    if (count > 0)
        return can_fire[random_number_below((uint32_t)count)];
    if (the_last_one_is_enabled)
        return industry_that_fires_last;
    return NOTHING_CAN_FIRE;
}


/* RULE "rounds" (paper, Proposition 2).
 * A round is: every import delivery once, then every industry once, in the
 * order of the tables. The run is 52 rounds. If the next transition of the
 * round cannot fire, the run stops there. */
static int choose_by_rounds(long firings_so_far)
{
    int transitions_in_a_round = number_of_imported_products + number_of_industries;
    int place_in_the_round = (int)(firings_so_far % transitions_in_a_round);

    if (place_in_the_round < number_of_imported_products) {
        int k = place_in_the_round;
        return deliveries_left[k] > 0 ? number_of_industries + k : NOTHING_CAN_FIRE;
    }
    int industry = place_in_the_round - number_of_imported_products;
    return industry_is_enabled(industry) ? industry : NOTHING_CAN_FIRE;
}


/* ============================================================================
 *  PART 7  -  READING THE COMMAND LINE AND THE PLAN      (you can skip this part)
 * ========================================================================== */

/* The text after "name=" on the command line, or `if_missing`. */
static const char *value_of(int argc, char **argv, const char *name, const char *if_missing)
{
    size_t length = strlen(name);
    for (int a = 1; a < argc; a++)
        if (strncmp(argv[a], name, length) == 0 && argv[a][length] == '=')
            return argv[a] + length + 1;
    return if_missing;
}

static void stop_with_message(const char *message)
{
    fprintf(stderr, "simulator: %s\n", message);
    exit(1);
}

/* The names that an argument may have. Any other name stops the program:
 * a mistyped name ("week=9") would otherwise be ignored without a word, and
 * the program would use 52 weeks. */
static const char *KNOWN_NAMES[] = { "plan", "weeks", "runs", "seed", "rule", "last", "first", "week_of_use",
                                     "save_stops", "save_order", "save_opening_stock" };
#define NUMBER_OF_KNOWN_NAMES ((int)(sizeof KNOWN_NAMES / sizeof KNOWN_NAMES[0]))

static void check_the_names(int argc, char **argv)
{
    for (int a = 1; a < argc; a++) {
        int known = 0;
        for (int k = 0; k < NUMBER_OF_KNOWN_NAMES; k++) {
            size_t length = strlen(KNOWN_NAMES[k]);
            if (strncmp(argv[a], KNOWN_NAMES[k], length) == 0 && argv[a][length] == '=')
                known = 1;
        }
        if (!known) {
            fprintf(stderr, "simulator: \"%s\" is not an argument of this program (see the top of simulator.c)\n", argv[a]);
            exit(1);
        }
    }
}

/* A whole number from the command line. It must lie from `smallest` to `largest`. */
static long long whole_number_of(int argc, char **argv, const char *name, const char *if_missing,
                                 long long smallest, long long largest)
{
    const char *text = value_of(argc, argv, name, if_missing);
    char *end;
    errno = 0;
    long long number = strtoll(text, &end, 10);
    if (*text == '\0' || *end != '\0' || errno != 0 || number < smallest || number > largest) {
        fprintf(stderr, "simulator: %s=%s must be a whole number from %lld to %lld\n", name, text, smallest, largest);
        exit(1);
    }
    return number;
}

static long long read_one_number(FILE *file)
{
    long long number;
    if (fscanf(file, "%lld", &number) != 1)
        stop_with_message("a file ended too early or holds something that is not a whole number");
    if (number < 0)
        stop_with_message("a file holds a negative number; tokens are never negative");
    return number;
}

/* Close a file that the program wrote, and stop if the disk did not take everything. */
static void close_or_stop(FILE *file)
{
    int something_failed = ferror(file);
    if (fclose(file) != 0 || something_failed)
        stop_with_message("a file could not be written completely (is the disk full?)");
}

/* The plan file, written by step 2:
 *   line 1                     number of products, number of industries
 *   one line per product       what each industry takes of it
 *   one line per product       what each industry adds to it
 *   last line                  one import delivery of each product (0 = not imported)   */
static void read_the_plan(const char *path)
{
    FILE *file = fopen(path, "r");
    if (file == NULL)
        stop_with_message("the plan file cannot be opened (run step 2 first)");

    long long products = read_one_number(file);
    long long industries = read_one_number(file);
    if (products < 1 || industries < 1 || products > MAX_SECTORS || industries > MAX_SECTORS)
        stop_with_message("the plan must have from 1 to MAX_SECTORS products and industries");
    number_of_products = (int)products;
    number_of_industries = (int)industries;

    for (int product = 0; product < number_of_products; product++)
        for (int industry = 0; industry < number_of_industries; industry++)
            takes[product][industry] = read_one_number(file);
    for (int product = 0; product < number_of_products; product++)
        for (int industry = 0; industry < number_of_industries; industry++)
            adds[product][industry] = read_one_number(file);
    for (int product = 0; product < number_of_products; product++)
        import_delivery[product] = read_one_number(file);
    fclose(file);

    /* What follows from the plan. */
    number_of_imported_products = 0;
    for (int product = 0; product < number_of_products; product++) {
        long long taken = 0, added = 0;
        for (int industry = 0; industry < number_of_industries; industry++) {
            taken += takes[product][industry];
            added += adds[product][industry];
        }
        week_of_use[product] = taken;                                         /* Equation 5 */
        final_demand[product] = added + import_delivery[product] - taken;     /* Equation 4 */
        if (final_demand[product] < 0)
            stop_with_message("the plan gives a product less supply than use");
        if (import_delivery[product] > 0) {
            imported_product[number_of_imported_products] = product;
            number_of_imported_products += 1;
        }
    }
    firings_of_a_completed_run =
        (long)BATCHES_PER_YEAR * (number_of_industries + number_of_imported_products);
}

/* Replace week_of_use with the numbers in a file (one per product). The paper
 * uses this once: the net without self-loops, started from the opening stock
 * of the year-plan net. */
static void read_the_week_of_use(const char *path)
{
    FILE *file = fopen(path, "r");
    if (file == NULL)
        stop_with_message("the week_of_use file cannot be opened");
    for (int product = 0; product < number_of_products; product++)
        week_of_use[product] = read_one_number(file);
    fclose(file);
}


/* ============================================================================
 *  PART 8  -  MAIN: MAKE THE RUNS AND COUNT
 * ========================================================================== */

/* One record of the save_stops file, for a run that stopped early:
 *   the number of the run, the number of firings        (two 32-bit whole numbers)
 *   the batches left of every industry                  (32-bit whole numbers)
 *   the final stock of every product                    (64-bit whole numbers)
 * The numbers are written as this computer holds them (lowest byte first on
 * every common processor of today, which is how step 6 reads them). */
static void save_the_stop(FILE *file, long run, long firings)
{
    int32_t header[2] = { (int32_t)run, (int32_t)firings };
    fwrite(header, sizeof(int32_t), 2, file);
    for (int industry = 0; industry < number_of_industries; industry++) {
        int32_t left = batches_left[industry];
        fwrite(&left, sizeof(int32_t), 1, file);
    }
    fwrite(stock, sizeof(long long), (size_t)number_of_products, file);
    if (ferror(file))
        stop_with_message("the save_stops file could not be written completely (is the disk full?)");
}

static void save_the_order(const char *path, long firings)
{
    FILE *file = fopen(path, "w");
    if (file == NULL)
        stop_with_message("the save_order file cannot be written");
    for (long position = 0; position < firings; position++)
        fprintf(file, "%d\n", order_of_firings[position]);
    close_or_stop(file);
}

static void save_the_opening_stock(const char *path)
{
    FILE *file = fopen(path, "w");
    if (file == NULL)
        stop_with_message("the save_opening_stock file cannot be written");
    for (int product = 0; product < number_of_products; product++)
        fprintf(file, "%lld\n", opening_stock[product]);
    close_or_stop(file);
}

/* Proposition 1 of the paper, checked for every completed run: at the end,
 * every product holds its opening stock plus 52 batches of final demand. */
static void check_the_balance(void)
{
    for (int product = 0; product < number_of_products; product++) {
        long long expected = opening_stock[product] + (long long)BATCHES_PER_YEAR * final_demand[product];
        if (stock[product] != expected)
            stop_with_message("a completed run does not end with the stock that the state equation gives");
    }
}


int main(int argc, char **argv)
{
    /* ---- 1. What was asked ---- */
    check_the_names(argc, argv);
    const char *plan_path = value_of(argc, argv, "plan", NULL);
    if (plan_path == NULL)
        stop_with_message("usage: simulator plan=FILE weeks=W runs=R seed=S rule=random|rounds "
                          "[last=J] [first=J] [week_of_use=FILE] [save_stops=FILE] [save_order=FILE] "
                          "[save_opening_stock=FILE]");
    read_the_plan(plan_path);                                   /* first, because last= and first= name its industries */

    const char *weeks_text = value_of(argc, argv, "weeks", "52");
    read_the_weeks(weeks_text);
    long runs = (long)whole_number_of(argc, argv, "runs", "1", 1, 1000000000);
    uint64_t seed = (uint64_t)whole_number_of(argc, argv, "seed", "1", 0, LLONG_MAX);
    const char *rule = value_of(argc, argv, "rule", "random");
    int rule_is_rounds = strcmp(rule, "rounds") == 0;
    if (!rule_is_rounds && strcmp(rule, "random") != 0)
        stop_with_message("the rule must be random or rounds");
    /* -1 means: no industry is treated in a special way */
    industry_that_fires_last = (int)whole_number_of(argc, argv, "last", "-1", NO_INDUSTRY, number_of_industries - 1);
    industry_that_fires_first = (int)whole_number_of(argc, argv, "first", "-1", NO_INDUSTRY, number_of_industries - 1);
    const char *week_of_use_path = value_of(argc, argv, "week_of_use", NULL);
    const char *stops_path = value_of(argc, argv, "save_stops", NULL);
    const char *order_path = value_of(argc, argv, "save_order", NULL);
    const char *opening_stock_path = value_of(argc, argv, "save_opening_stock", NULL);

    /* ---- 2. Get ready ---- */
    if (week_of_use_path != NULL)
        read_the_week_of_use(week_of_use_path);
    set_the_opening_stock();
    if (opening_stock_path != NULL)
        save_the_opening_stock(opening_stock_path);
    make_the_lists();
    start_the_random_numbers(seed);

    FILE *stops_file = NULL;
    if (stops_path != NULL) {
        stops_file = fopen(stops_path, "wb");
        if (stops_file == NULL)
            stop_with_message("the save_stops file cannot be written");
    }

    /* ---- 3. The runs ---- */
    long completed = 0;
    long stopped = 0;
    long fewest_firings_in_a_stopped_run = -1;
    int the_order_is_saved = 0;

    for (long run = 0; run < runs; run++) {
        start_a_run();
        long firings = 0;

        for (;;) {
            int transition = rule_is_rounds ? choose_by_rounds(firings) : choose_at_random();
            if (transition == NOTHING_CAN_FIRE)
                break;
            fire(transition);
            order_of_firings[firings] = transition;
            firings += 1;
        }

        if (firings == firings_of_a_completed_run) {
            completed += 1;
            check_the_balance();
        } else {
            stopped += 1;
            if (fewest_firings_in_a_stopped_run < 0 || firings < fewest_firings_in_a_stopped_run)
                fewest_firings_in_a_stopped_run = firings;
            if (stops_file != NULL)
                save_the_stop(stops_file, run, firings);
            if (order_path != NULL && !the_order_is_saved) {
                save_the_order(order_path, firings);
                the_order_is_saved = 1;
            }
        }
    }
    if (stops_file != NULL)
        close_or_stop(stops_file);

    /* ---- 4. The result, on one line ---- */
    printf("rule=%s weeks=%s runs=%ld completed=%ld stopped=%ld "
           "fewest_firings_in_a_stopped_run=%ld firings_of_a_completed_run=%ld seed=%llu\n",
           rule, weeks_text, runs, completed, stopped,
           fewest_firings_in_a_stopped_run, firings_of_a_completed_run, (unsigned long long)seed);
    return 0;
}
