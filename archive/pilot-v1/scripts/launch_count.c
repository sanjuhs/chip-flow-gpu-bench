// Count CUDA driver kernel launches during a separate, untimed backend check.
#include <cupti.h>
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>

static _Atomic unsigned long launches;
static CUpti_SubscriberHandle subscriber;
static CUptiResult subscribed;
static void CUPTIAPI observe(void *unused, CUpti_CallbackDomain domain,
                             CUpti_CallbackId id, const void *event) {
    const CUpti_CallbackData *cb = event;
    if (domain == CUPTI_CB_DOMAIN_DRIVER_API && cb->callbackSite == CUPTI_API_ENTER &&
        strncmp(cb->functionName, "cuLaunchKernel", 14) == 0)
        atomic_fetch_add(&launches, 1);
}
__attribute__((constructor)) static void begin(void) {
    subscribed = cuptiSubscribe(&subscriber, observe, NULL);
    if (subscribed == CUPTI_SUCCESS)
        subscribed = cuptiEnableDomain(1, subscriber, CUPTI_CB_DOMAIN_DRIVER_API);
}
__attribute__((destructor)) static void finish(void) {
    fprintf(stderr, "CUPTI_STATUS=%d KERNEL_LAUNCHES=%lu\n", subscribed, atomic_load(&launches));
}
