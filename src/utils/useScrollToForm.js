import { useRef } from "react";

export default function useScrollToForm() {
    const formRef = useRef(null);
    const scrollToForm = () =>
        setTimeout(() => formRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
    return [formRef, scrollToForm];
}
