# InfraCloud link audit, 19 December 2026

All 56 pages in the live ssudake.com sitemap were checked for links and canonical tags.
Six pages contained 22 references to 13 different InfraCloud URLs.
Eleven URLs returned HTTP 301 to the Improving homepage, which returned HTTP 200.
Two redirected directly to relevant service pages.
The PowerPoint sources contained one more distinct URL, also redirected to the homepage.

## Article redirects for the InfraCloud domain owner

These are proposed permanent redirects for the old domain.
The updated blog and decks link directly to these destinations.
No server rules on the old domain were changed.

| Old path under www.infracloud.io | Verified destination | Where used |
| --- | --- | --- |
| `/blogs/using-coredns-effectively-kubernetes/` | [CoreDNS on Improving](https://www.improving.com/thoughts/using-coredns-effectively-kubernetes/) | Post |
| `/blogs/guide-to-nvidia-gpu-operator-in-kubernetes/` | [NVIDIA GPU Operator on Improving](https://www.improving.com/thoughts/guide-to-nvidia-gpu-operator-in-kubernetes/) | Post, platform engineering slides 27 and 41, and notes for slide 41 |
| `/blogs/retrieval-augmented-generation-using-data-with-llms/` | [Retrieval-augmented generation on Improving](https://www.improving.com/thoughts/retrieval-augmented-generation-using-data-with-llms/) | Post and RAG notes for slide 7 |
| `/blogs/introduction-to-nvidia-network-operator/` | [NVIDIA Network Operator on Improving](https://www.improving.com/thoughts/introduction-to-nvidia-network-operator/) | Platform engineering slide 41 and notes for slide 41 |

Each destination responded with HTTP 200 and identified itself as canonical.
The first three also appear on [Sanket Sudake’s Improving profile](https://www.improving.com/profile/sanket-sudake/).
The network operator article is a separate reference in the deck.

## Articles without a verified migration

The equivalent Improving paths returned HTTP 404.
The author profile and Improving sitemap did not list matching articles.
Keep the original publication credits.
Use these local copies as canonical and include them in the blog sitemap.
If the publisher approves using the author’s archived copies, the old domain can redirect to these URLs.

| Old article path | Archived copy |
| --- | --- |
| `/blogs/kubeflow-machine-learning-kubernetes/` | [Kubeflow](https://ssudake.com/posts/kubeflow-kubernetes/) |
| `/blogs/hybrid-virtual-kubelet/` | [Virtual Kubelet](https://ssudake.com/posts/virtual-kubelet/) |

## Other references

The following changes address the surrounding text on ssudake.com.
Only the two service redirects in the first two rows have verified direct equivalents.

| Old path | Result and action |
| --- | --- |
| `/kubernetes-consulting-partner/` | Keep the existing redirect to [Kubernetes consulting](https://www.improving.com/expertise/applications/cloud-native-development/kubernetes-consulting-partner/). Link to [controller fundamentals](https://ssudake.com/books/k8s-worksheet/controller-fundamentals/) where the text explains how Kubeflow works. |
| `/observability-consulting/` | Keep the existing redirect to [observability consulting](https://www.improving.com/expertise/applications/cloud-native-development/observability-consulting/). |
| `https://infracloud.io` | The About page links to [Improving Pune](https://www.improving.com/locations/pune/) and the [acquisition announcement](https://www.improving.com/thoughts/newsroom/infracloud-acquisition/). |
| `/blogs/machine-learning-kubernetes/` | Remove the pointer to a missing illustration. No matching article was found. |
| `/build-ai-cloud/` | Link to the [Kubernetes GPU scheduling guide](https://kubernetes.io/docs/tasks/manage-gpus/scheduling-gpus/) for notebook resource requests. |
| `/monolith-microservices-modernization/` | Link the deployment example to [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) and remove the repeated link. |
| `/cloud-native-networking-services/` | Link the question to the networking section and the explanation to [Networking and CNI](https://ssudake.com/books/k8s-worksheet/networking-cni/). |
| `/data-storage-consulting-services/` | Link to [Storage and CSI](https://ssudake.com/books/k8s-worksheet/storage-csi/). |
