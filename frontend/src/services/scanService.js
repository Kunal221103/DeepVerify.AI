import api from "./api";

export async function scanMedia(file) {

    const formData = new FormData();

    formData.append("file", file);

    const response = await api.post(
        "/scan",
        formData
    );

    return response.data;
}
