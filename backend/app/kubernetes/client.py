from kubernetes import client, config
from kubernetes.config.config_exception import ConfigException


def get_kubernetes_client():

    try:
        config.load_incluster_config()
        print("Connected using in-cluster configuration")

    except ConfigException:
        config.load_kube_config()
        print("Connected using local kubeconfig")

    return client.CoreV1Api()


v1 = get_kubernetes_client()

apps_v1 = client.AppsV1Api()
